import { DatePipe, SlicePipe } from '@angular/common';
import { ScrollingModule } from '@angular/cdk/scrolling';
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
import { MatIconModule } from '@angular/material/icon';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { DetectionAlertService } from '@app/core/services/detection-alert.service';
import { PipelineResponse } from '@app/core/models';
import { PipelineService } from '@app/core/services/pipeline.service';
import { TokenService } from '@app/core/services/token.service';
import { UserPreferencesService } from '@app/core/services/user-preferences.service';
import { WebSocketService } from '@app/core/services/websocket.service';
import { resolveApiMediaUrl } from '@app/core/utils/api-media-url';
import { MAX_CONCURRENT_LIVE_PLAYERS } from '@app/core/constants/live-player-limits';
import { CameraService } from '@app/core/services/camera.service';
import { WallSlotPlayerComponent } from '@app/shared/components/wall-slot-player/wall-slot-player.component';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { EventDetailDialogComponent } from '@app/shared/components/event-detail/event-detail-dialog.component';
import { eventResponseFromLivePayload } from '@app/shared/components/event-detail/event-detail-from-live';
import { ViewToggleComponent } from '@app/shared/components/view-toggle/view-toggle.component';
import { CarouselComponent } from '@app/shared/components/carousel/carousel.component';
import {
  IVAP_VIDEO_WALL_EVENT_FILTER,
  IVAP_VIDEO_WALL_LAYOUT,
} from '@app/shared/components/view-toggle/view-toggle.presets';

const MAX_EVENTS = 50;
const WALL_STATE_KEY = 'ivap_video_wall_state';
/** Legacy: JSON array of 4 slot pipeline ids */
const WALL_SLOTS_KEY_LEGACY = 'ivap_video_wall_slots';

export type WallLayoutMode = '1x1' | '2x2' | '3x3';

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
  host: {
    class: 'ivap-m3-native block min-h-0 h-full overflow-auto',
  },
  imports: [
    DatePipe,
    SlicePipe,
    RouterLink,
    TranslateModule,
    MatIconModule,
    MatButtonModule,
    MatProgressSpinnerModule,
    MatTooltipModule,
    ScrollingModule,
    WallSlotPlayerComponent,
    ViewToggleComponent,
    CarouselComponent,
  ],
  templateUrl: './video-wall.component.html',
})
export class VideoWallComponent implements OnInit {
  readonly layoutToggleOptions = IVAP_VIDEO_WALL_LAYOUT;
  readonly eventFilterToggleOptions = IVAP_VIDEO_WALL_EVENT_FILTER;

  private pipelineService = inject(PipelineService);
  private cameraService = inject(CameraService);
  private wsService = inject(WebSocketService);
  private destroyRef = inject(DestroyRef);
  private router = inject(Router);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private dialog = inject(MatDialog);
  private tokenService = inject(TokenService);
  private detectionAlert = inject(DetectionAlertService);
  private userPreferences = inject(UserPreferencesService);

  pipelines = signal<PipelineResponse[]>([]);
  /** camera_id → preview still (slots beyond the live player cap). */
  cameraPreviewById = signal<Record<string, string | null>>({});
  layoutMode = signal<WallLayoutMode>('2x2');
  slotIds = signal<string[]>(['', '', '', '']);
  eventFilter = signal<'wall' | 'all'>('wall');
  wallEvents = signal<VideoWallEventItem[]>([]);

  activeSlotCount = computed(() => this.slotIds().filter((s) => s && String(s).trim()).length);

  slotCount = computed(() => this._slotCountForLayout(this.layoutMode()));

  wallSlotIndices = computed(() =>
    Array.from({ length: this.slotCount() }, (_, i) => i),
  );

  /**
   * First N filled slots (by index order) get a live player; the rest use stills.
   * Matches Command Center / pipelines grid caps.
   */
  liveSlotIndices = computed(() => {
    const filled: number[] = [];
    this.slotIds().forEach((id, idx) => {
      if (id && String(id).trim()) filled.push(idx);
    });
    return new Set(filled.slice(0, MAX_CONCURRENT_LIVE_PLAYERS));
  });

  gridClass = computed(() => {
    switch (this.layoutMode()) {
      case '1x1':
        return 'grid grid-cols-1 gap-4 max-w-5xl mx-auto w-full';
      case '3x3':
        return 'grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4';
      default:
        return 'grid grid-cols-1 md:grid-cols-2 gap-4';
    }
  });

  private nextEventId = 0;

  /** Stable trackBy for cdkVirtualFor — avoid DOM thrash when wallEvents() prepends new items. */
  trackEventById = (_: number, e: VideoWallEventItem): number => e.id;

  private _slotCountForLayout(m: WallLayoutMode): number {
    if (m === '1x1') return 1;
    if (m === '3x3') return 9;
    return 4;
  }

  private saveState(layout: WallLayoutMode, slots: string[]): void {
    try {
      localStorage.setItem(WALL_STATE_KEY, JSON.stringify({ layout, slots }));
    } catch {
      /* quota */
    }
    this.userPreferences.patch({ video_wall: { layout, slots } }).subscribe();
  }

  private restoreState(): { layout: WallLayoutMode; slots: string[] } {
    try {
      const raw = localStorage.getItem(WALL_STATE_KEY);
      if (raw) {
        const o = JSON.parse(raw) as { layout?: string; slots?: unknown };
        const layout: WallLayoutMode =
          o?.layout === '1x1' || o?.layout === '3x3' ? o.layout : '2x2';
        const need = this._slotCountForLayout(layout);
        let slots = Array.isArray(o?.slots) ? (o.slots as unknown[]).map((x) => String(x ?? '')) : [];
        if (slots.length < need) {
          slots = [...slots, ...Array(need - slots.length).fill('')];
        }
        if (slots.length > need) slots = slots.slice(0, need);
        return { layout, slots };
      }
    } catch {
      /* parse */
    }
    try {
      const raw = localStorage.getItem(WALL_SLOTS_KEY_LEGACY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed)) {
          const s = parsed.map((x: unknown) => String(x ?? ''));
          const four = [...s, '', '', '', ''].slice(0, 4);
          return { layout: '2x2', slots: four };
        }
      }
    } catch {
      /* */
    }
    return { layout: '2x2', slots: ['', '', '', ''] };
  }

  onLayoutModeChange(value: string): void {
    if (value === '1x1' || value === '2x2' || value === '3x3') {
      this.setLayoutMode(value);
    }
  }

  setLayoutMode(mode: WallLayoutMode): void {
    const need = this._slotCountForLayout(mode);
    const prev = this.slotIds();
    const next = prev.slice(0, need);
    while (next.length < need) next.push('');
    this.layoutMode.set(mode);
    this.slotIds.set(next);
    this.saveState(mode, next);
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

  /** กล้อง browser — worker รับเฟรมจาก Redis เมื่อมีแท็บส่งฟีดเปิดอยู่ */
  pipelineById(pipelineId: string): PipelineResponse | undefined {
    return this.pipelines().find((x) => x.id === pipelineId);
  }

  isLiveSlot(slotIndex: number): boolean {
    return this.liveSlotIndices().has(slotIndex);
  }

  slotPreviewUrl(pipelineId: string): string | null {
    const p = this.pipelineById(pipelineId);
    if (!p?.camera_id) return null;
    return this.snapshotUrl(this.cameraPreviewById()[p.camera_id] ?? null);
  }

  ngOnInit(): void {
    const st = this.restoreState();
    this.layoutMode.set(st.layout);
    this.slotIds.set(st.slots);

    this.userPreferences.get().subscribe({
      next: (prefs) => {
        const remote = prefs['video_wall'] as { layout?: string; slots?: unknown } | undefined;
        if (remote) {
          const layout: WallLayoutMode =
            remote.layout === '1x1' || remote.layout === '3x3' ? remote.layout : '2x2';
          const need = this._slotCountForLayout(layout);
          let slots = Array.isArray(remote.slots)
            ? (remote.slots as unknown[]).map((x) => String(x ?? ''))
            : [];
          if (slots.length < need) {
            slots = [...slots, ...Array(need - slots.length).fill('')];
          }
          if (slots.length > need) slots = slots.slice(0, need);
          this.layoutMode.set(layout);
          this.slotIds.set(slots);
          try {
            localStorage.setItem(WALL_STATE_KEY, JSON.stringify({ layout, slots }));
          } catch {
            /* quota */
          }
        }
      },
      error: () => { /* ignore — fall back to localStorage state already set above */ },
    });

    this.pipelineService.list().subscribe({
      next: (rows) => {
        const list = Array.isArray(rows) ? rows : [];
        this.pipelines.set(list);
        // เชื่อม stream สำหรับ slot ที่บันทึกไว้เดิม
      },
    });

    this.cameraService.list().subscribe({
      next: (cams) => {
        const map: Record<string, string | null> = {};
        for (const c of cams ?? []) {
          map[c.id] = c.preview_image_url ?? null;
        }
        this.cameraPreviewById.set(map);
      },
      error: () => undefined,
    });

    this.wsService
      .connectEvents()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (ev: Record<string, unknown>) => this.onLiveEvent(ev),
      });
  }

  onEventFilterChange(value: string): void {
    if (value === 'wall' || value === 'all') {
      this.eventFilter.set(value);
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
      ...APP_M3_DIALOG_DEFAULTS,
      data,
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
    this.saveState(this.layoutMode(), next);
  }

  onWallSlotStreamTimedOut(): void {
    this.toastr.warning(
      this.translate.instant('VIDEO_WALL.STREAM_TIMEOUT'),
      '',
      { timeOut: 6000, progressBar: true },
    );
  }

  private notifyDetection(ev: Record<string, unknown>): void {
    const status = ev['status'] as string | undefined;
    if (status && status !== 'pending') return;

    // Sound + a11y already handled globally on this route; show cyber toast only.
    this.detectionAlert.showDetectionToast(ev, {
      playSound: false,
      announce: false,
      blinkTitle: false,
    });
  }
}
