import { DatePipe, SlicePipe } from '@angular/common';
import {
  Component,
  computed,
  DestroyRef,
  inject,
  OnInit,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { MatDialog } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatButtonToggleChange, MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { EMPTY, Subscription, TimeoutError, catchError, finalize, timeout } from 'rxjs';
import { PipelineResponse } from '../../core/models';
import { PipelineService } from '../../core/services/pipeline.service';
import { TokenService } from '../../core/services/token.service';
import { WebSocketService } from '../../core/services/websocket.service';
import { resolveApiMediaUrl } from '../../core/utils/api-media-url';
import { EventDetailDialogComponent } from '../events/event-detail-dialog.component';
import { eventResponseFromLivePayload } from '../events/event-detail-from-live';

const MAX_EVENTS = 50;
const WALL_SLOTS_KEY = 'ivap_video_wall_slots';
/** ถ้าไม่มีเฟรมแรกภายในเวลานี้ ให้ปิดสปินเนอร์ (สตรีมค้าง / ไม่ส่งรูป) */
const STREAM_FIRST_FRAME_MS = 30_000;

export interface VideoWallEventItem {
  id: number;
  event_type: string;
  pipeline_id: string;
  confidence: number | null;
  snapshot_url: string | null;
  clip_url: string | null;
  payload: Record<string, unknown> | null;
  camera_id: string | null;
  company_id: string | null;
  at: Date;
  onWallSlot: boolean;
  highlight: boolean;
}

@Component({
  selector: 'app-video-wall',
  standalone: true,
  imports: [
    DatePipe,
    SlicePipe,
    RouterLink,
    TranslateModule,
    MatFormFieldModule,
    MatSelectModule,
    MatIconModule,
    MatButtonModule,
    MatButtonToggleModule,
    MatTooltipModule,
    MatProgressSpinnerModule,
  ],
  templateUrl: './video-wall.component.html',
})
export class VideoWallComponent implements OnInit {
  private pipelineService = inject(PipelineService);
  private wsService = inject(WebSocketService);
  private destroyRef = inject(DestroyRef);
  private router = inject(Router);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private dialog = inject(MatDialog);
  private tokenService = inject(TokenService);

  private alertSound: HTMLAudioElement | null = null;

  pipelines = signal<PipelineResponse[]>([]);
  slotIds = signal<string[]>(['', '', '', '']);
  /** True while waiting for first decoded frame on that slot after pipeline selection. */
  slotLoading = signal<boolean[]>([false, false, false, false]);
  eventFilter = signal<'wall' | 'all'>('wall');
  wallEvents = signal<VideoWallEventItem[]>([]);

  activeSlotCount = computed(() => this.slotIds().filter((s) => s && String(s).trim()).length);

  private subs: (Subscription | undefined)[] = [undefined, undefined, undefined, undefined];
  private nextEventId = 0;

  private saveSlots(ids: string[]): void {
    try { localStorage.setItem(WALL_SLOTS_KEY, JSON.stringify(ids)); } catch { /* quota exceeded */ }
  }

  private restoreSlots(): string[] {
    try {
      const raw = localStorage.getItem(WALL_SLOTS_KEY);
      if (!raw) return ['', '', '', ''];
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed) && parsed.length === 4) return parsed.map(String);
    } catch { /* parse error */ }
    return ['', '', '', ''];
  }

  imgId(i: number): string {
    return `video-wall-slot-${i}`;
  }

  /** Slot dropdown: human-readable label + status. */
  slotPipelineLabel(p: PipelineResponse): string {
    const name =
      p.camera_name && p.model_name
        ? `${p.camera_name} → ${p.model_name}`
        : p.camera_name || p.model_name || p.id.slice(0, 8);
    const st = p.status === 'running' ? this.translate.instant('PIPELINES.RUNNING') : this.translate.instant('PIPELINES.STOPPED');
    return `${name} · ${st}`;
  }

  ngOnInit(): void {
    try {
      this.alertSound = new Audio('assets/sounds/alert.mp3');
      this.alertSound.volume = 0.5;
    } catch {
      /* no audio */
    }

    // กู้คืน slot config จาก localStorage
    const saved = this.restoreSlots();
    this.slotIds.set(saved);

    this.pipelineService.list().subscribe({
      next: (rows) => {
        const list = Array.isArray(rows) ? rows : [];
        this.pipelines.set(list);
        // เชื่อม stream สำหรับ slot ที่บันทึกไว้เดิม
        saved.forEach((id, i) => { if (id?.trim()) this.onSlotChange(i); });
      },
    });

    this.wsService
      .connectEvents()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (ev: Record<string, unknown>) => this.onLiveEvent(ev),
      });
  }

  onEventFilterChange(ev: MatButtonToggleChange): void {
    const v = ev.value;
    if (v === 'wall' || v === 'all') {
      this.eventFilter.set(v);
    }
  }

  clearEvents(): void {
    this.wallEvents.set([]);
  }

  openLiveFromEventRow(ev: Event, pipelineId: string): void {
    const t = ev.target as HTMLElement | null;
    if (t?.closest('a')) return;
    void this.router.navigate(['/app', 'live', pipelineId]);
  }

  openLiveStream(pipelineId: string): void {
    void this.router.navigate(['/app', 'live', pipelineId]);
  }

  snapshotUrl(url: string | null | undefined): string | null {
    return resolveApiMediaUrl(url);
  }

  openWallEventDetail(e: VideoWallEventItem, domEv: MouseEvent): void {
    domEv.stopPropagation();
    const cid =
      e.company_id?.trim() ||
      this.tokenService.getCompanyId() ||
      '';
    if (!cid) {
      this.toastr.warning(this.translate.instant('VIDEO_WALL.DETAIL_NO_COMPANY'));
      return;
    }
    const data = eventResponseFromLivePayload({
      pipeline_id: e.pipeline_id,
      event_type: e.event_type,
      confidence: e.confidence,
      snapshot_url: e.snapshot_url,
      clip_url: e.clip_url,
      payload: e.payload,
      camera_id: e.camera_id,
      company_id: cid,
      at: e.at,
    });
    this.dialog.open(EventDetailDialogComponent, {
      width: 'min(720px, 96vw)',
      maxHeight: '90vh',
      data,
      autoFocus: false,
    });
  }

  private onLiveEvent(ev: Record<string, unknown>): void {
    const pid = String(ev['pipeline_id'] ?? '').trim();
    if (!pid) return;

    const eventType = String(ev['event_type'] ?? '');
    if (eventType.startsWith('PIPELINE_')) {
      return;
    }

    const slots = this.slotIds().map((s) => String(s).trim()).filter(Boolean);
    const onWall = slots.includes(pid);

    if (this.eventFilter() === 'wall') {
      if (slots.length === 0) return;
      if (!onWall) return;
    }

    const payloadRaw = ev['payload'];
    const payload =
      payloadRaw != null && typeof payloadRaw === 'object'
        ? (payloadRaw as Record<string, unknown>)
        : null;
    const camRaw = ev['camera_id'];
    const companyRaw = ev['company_id'];

    const row: VideoWallEventItem = {
      id: ++this.nextEventId,
      event_type: eventType || 'event',
      pipeline_id: pid,
      confidence: typeof ev['confidence'] === 'number' ? ev['confidence'] : null,
      snapshot_url: (ev['snapshot_url'] as string | null) ?? null,
      clip_url: (ev['clip_url'] as string | null) ?? null,
      payload,
      camera_id: camRaw != null && String(camRaw).trim() !== '' ? String(camRaw) : null,
      company_id: companyRaw != null && String(companyRaw).trim() !== '' ? String(companyRaw) : null,
      at: new Date(),
      onWallSlot: onWall,
      highlight: onWall,
    };

    this.wallEvents.update((list) => [row, ...list].slice(0, MAX_EVENTS));

    this.notifyDetection(ev);

    if (onWall) {
      const id = row.id;
      setTimeout(() => {
        this.wallEvents.update((list) =>
          list.map((x) => (x.id === id ? { ...x, highlight: false } : x)),
        );
      }, 2600);
    }
  }

  setSlot(slot: number, value: string): void {
    const next = [...this.slotIds()];
    next[slot] = value ?? '';
    this.slotIds.set(next);
    this.saveSlots(next);
    if (!next[slot]?.trim()) {
      this.patchSlotLoading(slot, false);
    }
    this.onSlotChange(slot);
  }

  private patchSlotLoading(slot: number, loading: boolean): void {
    const cur = [...this.slotLoading()];
    cur[slot] = loading;
    this.slotLoading.set(cur);
  }

  onSlotChange(slot: number): void {
    this.subs[slot]?.unsubscribe();
    this.subs[slot] = undefined;
    const id = this.slotIds()[slot]?.trim();
    if (!id) {
      this.patchSlotLoading(slot, false);
      return;
    }
    this.patchSlotLoading(slot, true);
    const iid = this.imgId(slot);
    this.subs[slot] = this.wsService
      .connectStream(id)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        timeout({ first: STREAM_FIRST_FRAME_MS }),
        catchError((err) => {
          if (err instanceof TimeoutError) {
            this.toastr.warning(
              this.translate.instant('VIDEO_WALL.STREAM_TIMEOUT'),
              '',
              { timeOut: 6000, progressBar: true },
            );
          } else {
            this.toastr.error(this.translate.instant('VIDEO_WALL.STREAM_ERROR'));
          }
          return EMPTY;
        }),
        finalize(() => this.patchSlotLoading(slot, false)),
      )
      .subscribe({
        next: (blob: Blob) => {
          const canvas = document.getElementById(iid) as HTMLCanvasElement | null;
          if (!canvas) return;
          const url = URL.createObjectURL(blob);
          const img = new Image();
          img.onload = () => {
            const ctx = canvas.getContext('2d');
            if (canvas.width !== img.width) canvas.width = img.width;
            if (canvas.height !== img.height) canvas.height = img.height;
            ctx?.drawImage(img, 0, 0);
            URL.revokeObjectURL(url);
            this.patchSlotLoading(slot, false);
          };
          img.onerror = () => {
            URL.revokeObjectURL(url);
            this.patchSlotLoading(slot, false);
          };
          img.src = url;
        },
      });
  }

  private notifyDetection(ev: Record<string, unknown>): void {
    const status = ev['status'] as string | undefined;
    if (status && status !== 'pending') return;

    const eventType = String(ev['event_type'] ?? 'Detection');
    const confidence = ev['confidence'] as number | undefined;
    const confStr = confidence != null ? ` (${(confidence * 100).toFixed(0)}%)` : '';
    this.toastr.warning(
      `${eventType}${confStr}`,
      this.translate.instant('VIDEO_WALL.ALERT_TITLE'),
      { timeOut: 6000, progressBar: true },
    );
    try {
      this.alertSound?.play();
    } catch {
      /* blocked by browser */
    }
  }
}
