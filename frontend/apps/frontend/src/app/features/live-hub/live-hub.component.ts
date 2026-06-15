import { DatePipe, SlicePipe } from '@angular/common';
import {
  Component,
  DestroyRef,
  computed,
  inject,
  OnInit,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatSelectModule } from '@angular/material/select';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { forkJoin } from 'rxjs';
import { APP_M3_DIALOG_DEFAULTS } from '../../core/dialog/app-dialog-defaults';
import {
  CameraResponse,
  EventResponse,
  LocationResponse,
  PipelineResponse,
} from '../../core/models';
import { CameraService } from '../../core/services/camera.service';
import { EventService } from '../../core/services/event.service';
import { LocationService } from '../../core/services/location.service';
import { PipelineService } from '../../core/services/pipeline.service';
import { TokenService } from '../../core/services/token.service';
import { WebSocketService } from '../../core/services/websocket.service';
import { environment } from '../../../environments/environment';
import { CameraPreviewDialogComponent } from '../cameras/camera-preview-dialog.component';
import { WallSlotPlayerComponent } from '../video-wall/wall-slot-player.component';
import { IvapFormFieldDirective } from '../../shared/components/ivap-form-field/ivap-form-field.directive';
import { MatFormFieldModule } from '@angular/material/form-field';
import { IVAP_FIELD_WIDTH_FULL } from '../../shared/components/ivap-form-field/ivap-form-field.constants';

const MAX_HUB_EVENTS = 40;
const LIVE_HUB_QUICK_WALL_KEY = 'ivap_live_hub_quick_wall_slots';

export interface CameraPipelineGroup {
  cameraId: string;
  cameraName: string;
  pipelines: PipelineResponse[];
}

export interface LiveHubEventRow {
  id: number;
  event_type: string;
  pipeline_id: string;
  camera_id: string | null;
  camera_name: string | null;
  confidence: number | null;
  at: Date;
}

@Component({
  selector: 'app-live-hub',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    RouterLink,
    MatIconModule,
    MatButtonModule,
    MatSelectModule,
    MatFormFieldModule,
    IvapFormFieldDirective,
    TranslateModule,
    DatePipe,
    SlicePipe,
    WallSlotPlayerComponent,
  ],
  templateUrl: './live-hub.component.html',
})
export class LiveHubComponent implements OnInit {
  readonly fieldWidthFull = IVAP_FIELD_WIDTH_FULL;

  private pipelineService = inject(PipelineService);
  private cameraService = inject(CameraService);
  private locationService = inject(LocationService);
  private eventService = inject(EventService);
  private wsService = inject(WebSocketService);
  private tokenService = inject(TokenService);
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private dialog = inject(MatDialog);
  private destroyRef = inject(DestroyRef);
  private translate = inject(TranslateService);
  private toastr = inject(ToastrService);

  /** ช่อง Quick wall 2×2 (เก็บ localStorage แยกจากหน้า Video wall เต็ม) */
  quickWallSlots = signal<string[]>(['', '', '', '']);

  loading = signal(true);
  loadError = signal<string | null>(null);

  pipelines = signal<PipelineResponse[]>([]);
  cameras = signal<CameraResponse[]>([]);
  locations = signal<LocationResponse[]>([]);

  cameraPipelineGroups = signal<CameraPipelineGroup[]>([]);
  private cameraNameById = new Map<string, string>();

  locationsWithMap = computed(() =>
    this.locations().filter((l) => (l.map_image_url ?? '').trim() !== ''),
  );

  selectedLocationId = signal<string>('');

  selectedLocation = computed(() => {
    const id = this.selectedLocationId();
    return this.locations().find((l) => l.id === id) ?? null;
  });

  mapCameras = computed(() => {
    const locId = this.selectedLocationId();
    if (!locId) return [];
    return this.cameras().filter(
      (c) =>
        c.location_id === locId &&
        c.map_pos_x != null &&
        c.map_pos_y != null &&
        typeof c.map_pos_x === 'number' &&
        typeof c.map_pos_y === 'number',
    );
  });

  hubEvents = signal<LiveHubEventRow[]>([]);
  private nextEventId = 0;

  companyContextId(): string | undefined {
    const q = this.route.snapshot.queryParamMap.get('company_id')?.trim();
    if (q) return q;
    if (this.tokenService.getRole() === 'superadmin') return undefined;
    return this.tokenService.getCompanyId() ?? undefined;
  }

  ngOnInit(): void {
    this.quickWallSlots.set(this.restoreQuickWallSlots());

    this.route.queryParamMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(() => {
      this.bootstrap();
    });

    this.wsService
      .connectEvents()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (ev) => this.onLiveEvent(ev),
      });
  }

  private bootstrap(): void {
    this.loading.set(true);
    this.loadError.set(null);
    const cid = this.companyContextId();
    forkJoin({
      pipelines: this.pipelineService.list(cid),
      cameras: this.cameraService.list(cid),
      locations: this.locationService.list(cid),
    }).subscribe({
      next: ({ pipelines, cameras, locations }) => {
        const pList = Array.isArray(pipelines) ? pipelines : [];
        const cList = Array.isArray(cameras) ? cameras : [];
        const lList = Array.isArray(locations) ? locations : [];
        this.pipelines.set(pList);
        this.cameras.set(cList);
        this.locations.set(lList);

        this.cameraNameById.clear();
        for (const c of cList) {
          this.cameraNameById.set(c.id, c.name);
        }

        const byCam = new Map<string, PipelineResponse[]>();
        for (const p of pList) {
          const key = (p.camera_id ?? '').trim() || '_unknown';
          if (!byCam.has(key)) byCam.set(key, []);
          byCam.get(key)!.push(p);
        }
        const groups: CameraPipelineGroup[] = [];
        for (const [cameraId, pipes] of byCam) {
          const name =
            cameraId === '_unknown'
              ? '—'
              : this.cameraNameById.get(cameraId) ??
                pipes[0]?.camera_name?.trim() ??
                cameraId.slice(0, 8);
          pipes.sort((a, b) => (a.model_name ?? '').localeCompare(b.model_name ?? ''));
          groups.push({ cameraId: cameraId === '_unknown' ? '' : cameraId, cameraName: name, pipelines: pipes });
        }
        groups.sort((a, b) => a.cameraName.localeCompare(b.cameraName));
        this.cameraPipelineGroups.set(groups);

        const withMap = lList.filter((l) => (l.map_image_url ?? '').trim() !== '');
        const cur = this.selectedLocationId();
        if (!cur || !withMap.some((l) => l.id === cur)) {
          this.selectedLocationId.set(withMap[0]?.id ?? '');
        }

        this.loading.set(false);
        this.pruneQuickWallSlots(pList.map((p) => p.id));
        this.loadRecentEvents(cid);
      },
      error: (err) => {
        this.loadError.set(err.error?.detail ?? err.message ?? 'Failed to load');
        this.loading.set(false);
      },
    });
  }

  private loadRecentEvents(companyId?: string): void {
    this.eventService.list({ limit: 25, skip: 0, company_id: companyId }).subscribe({
        next: (res) => {
          const rows: LiveHubEventRow[] = (res.items ?? []).map((e: EventResponse) =>
            this.eventResponseToRow(e),
          );
          rows.sort((a, b) => b.at.getTime() - a.at.getTime());
          this.hubEvents.set(rows.slice(0, MAX_HUB_EVENTS));
        },
        error: () => {
          /* keep WS-only */
        },
      });
  }

  private eventResponseToRow(e: EventResponse): LiveHubEventRow {
    const camId = e.camera_id ?? null;
    return {
      id: ++this.nextEventId,
      event_type: e.event_type,
      pipeline_id: e.pipeline_id,
      camera_id: camId,
      camera_name: camId ? this.cameraNameById.get(camId) ?? null : null,
      confidence: e.confidence,
      at: new Date(e.created_at),
    };
  }

  private onLiveEvent(ev: Record<string, unknown>): void {
    const pid = String(ev['pipeline_id'] ?? '').trim();
    if (!pid) return;
    const eventType = String(ev['event_type'] ?? '');
    if (eventType.startsWith('PIPELINE_')) return;

    const camRaw = ev['camera_id'];
    const camId = camRaw != null && String(camRaw).trim() !== '' ? String(camRaw) : null;
    const conf = ev['confidence'];
    const c =
      typeof conf === 'number' ? conf : conf != null && !Number.isNaN(Number(conf)) ? Number(conf) : null;

    const row: LiveHubEventRow = {
      id: ++this.nextEventId,
      event_type: eventType || 'event',
      pipeline_id: pid,
      camera_id: camId,
      camera_name: camId ? this.cameraNameById.get(camId) ?? null : null,
      confidence: c,
      at: new Date(),
    };
    this.hubEvents.update((list) => [row, ...list].slice(0, MAX_HUB_EVENTS));
  }

  planUrl(loc: LocationResponse | null): string {
    if (!loc?.map_image_url) return '';
    const u = loc.map_image_url.trim();
    if (u.startsWith('http')) return u;
    return `${environment.staticUrl}${u.startsWith('/') ? u : `/${u}`}`;
  }

  onLocationSelect(id: string): void {
    this.selectedLocationId.set(id);
  }

  openLivePipeline(pipelineId: string): void {
    void this.router.navigate(['/app', 'live', pipelineId], {
      queryParamsHandling: 'merge',
    });
  }

  /** Running pipeline แรกของกล้อง — ถ้าไม่มีเปิดพรีวิวกล้อง */
  openCameraFromMap(cam: CameraResponse): void {
    const running = this.pipelines().find((p) => p.camera_id === cam.id && p.status === 'running');
    if (running) {
      this.openLivePipeline(running.id);
      return;
    }
    this.dialog.open(CameraPreviewDialogComponent, {
      ...APP_M3_DIALOG_DEFAULTS,
      data: cam,
    });
  }

  shortUuid(id: string): string {
    const t = id.trim();
    return t.length > 10 ? `${t.slice(0, 8)}…` : t;
  }

  quickWallSlotIndices(): number[] {
    return [0, 1, 2, 3];
  }

  pipelineById(id: string | undefined): PipelineResponse | undefined {
    if (!id) return undefined;
    return this.pipelines().find((x) => x.id === id);
  }

  quickSlotPipelineLabel(p: PipelineResponse): string {
    const name =
      p.camera_name && p.model_name
        ? `${p.camera_name} → ${p.model_name}`
        : p.camera_name || p.model_name || p.id.slice(0, 8);
    const st =
      p.status === 'running'
        ? this.translate.instant('PIPELINES.RUNNING')
        : this.translate.instant('PIPELINES.STOPPED');
    return `${name} · ${st}`;
  }

  setQuickWallSlot(slot: number, value: string): void {
    const next = [...this.quickWallSlots()];
    next[slot] = value ?? '';
    this.quickWallSlots.set(next);
    this.saveQuickWallSlots(next);
  }

  onQuickWallStreamTimedOut(): void {
    this.toastr.warning(this.translate.instant('VIDEO_WALL.STREAM_TIMEOUT'), '', {
      timeOut: 6000,
      progressBar: true,
    });
  }

  private restoreQuickWallSlots(): string[] {
    try {
      const raw = localStorage.getItem(LIVE_HUB_QUICK_WALL_KEY);
      if (raw) {
        const arr = JSON.parse(raw) as unknown;
        if (Array.isArray(arr)) {
          const s = arr.map((x) => String(x ?? ''));
          return [...s, '', '', '', ''].slice(0, 4);
        }
      }
    } catch {
      /* */
    }
    return ['', '', '', ''];
  }

  private saveQuickWallSlots(slots: string[]): void {
    try {
      localStorage.setItem(LIVE_HUB_QUICK_WALL_KEY, JSON.stringify(slots.slice(0, 4)));
    } catch {
      /* quota */
    }
  }

  /** ลบช่องที่อ้าง pipeline ที่ไม่มีในรายการแล้ว */
  private pruneQuickWallSlots(validIds: string[]): void {
    const set = new Set(validIds);
    const next = this.quickWallSlots().map((id) => (id && set.has(id) ? id : ''));
    if (next.some((v, i) => v !== this.quickWallSlots()[i])) {
      this.quickWallSlots.set(next);
      this.saveQuickWallSlots(next);
    }
  }
}
