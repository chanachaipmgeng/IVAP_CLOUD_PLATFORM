import { Component, computed, inject, OnInit, signal, DestroyRef } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Router } from '@angular/router';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { PageEvent } from '@angular/material/paginator';
import { MatMenuModule } from '@angular/material/menu';
import { Subject } from 'rxjs';
import { debounceTime, distinctUntilChanged } from 'rxjs/operators';
import { MatDialog, MatDialogRef } from '@angular/material/dialog';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { CameraService, CameraPingResult } from '@app/core/services/camera.service';
import { PipelineService } from '@app/core/services/pipeline.service';
import { TokenService } from '@app/core/services/token.service';
import { AuthService } from '@app/core/services/auth.service';
import { CameraResponse, UserResponse } from '@app/core/models';
import { CameraDialogComponent } from '@app/shared/components/camera-dialog/camera-dialog.component';
import { CameraPreviewDialogComponent } from '@app/shared/components/camera-preview-dialog/camera-preview-dialog.component';
import { isDirectHttpPlayableStream } from '@app/core/utils/camera-stream';
import { resolveApiMediaUrl } from '@app/core/utils/api-media-url';
import { AppBadgeComponent } from '@app/shared/components/app-badge/app-badge.component';
import { PingIndicatorComponent, PingStatus } from '@app/shared/components/ping-indicator/ping-indicator.component';
import {
  DataTableToolbarComponent,
  DataTableColumn,
} from '@app/shared/components/data-table-toolbar/data-table-toolbar.component';
import {
  ConfirmDialogComponent,
  ConfirmDialogData,
} from '@app/shared/components/confirm-dialog/confirm-dialog.component';
import { SkeletonLoaderComponent } from '@app/shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '@app/shared/components/empty-state/empty-state.component';
import { SavedViewsBarComponent } from '@app/shared/components/saved-views-bar/saved-views-bar.component';
import { ViewToggleComponent } from '@app/shared/components/view-toggle/view-toggle.component';
import { IVAP_VIEW_LIST_GRID } from '@app/shared/components/view-toggle/view-toggle.presets';
import { IvapPaginatorComponent } from '@app/shared/components/ivap-paginator/ivap-paginator.component';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import {
  IVAP_FIELD_WIDTH_FILTER_MD,
  IVAP_FIELD_WIDTH_FILTER_SEARCH,
  IVAP_FIELD_WIDTH_FILTER_SM,
} from '@app/shared/components/ivap-form-field/ivap-form-field.constants';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';

export interface CameraPipelineStats {
  total: number;
  running: number;
}

@Component({
  selector: 'app-camera-list',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatChipsModule,
    MatButtonToggleModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatTooltipModule,
    MatProgressSpinnerModule,
    MatMenuModule,
    AppBadgeComponent,
    PingIndicatorComponent,
    TranslateModule,
    DataTableToolbarComponent,
    SkeletonLoaderComponent,
    EmptyStateComponent,
    SavedViewsBarComponent,
    ViewToggleComponent,
    IvapPaginatorComponent,
    MatFormFieldModule,
    IvapFormFieldDirective,
    PageHeaderComponent,
  ],
  templateUrl: './camera-list.component.html',
})
export class CameraListComponent implements OnInit {
  readonly fieldWidthSearch = IVAP_FIELD_WIDTH_FILTER_SEARCH;
  readonly fieldWidthSm = IVAP_FIELD_WIDTH_FILTER_SM;
  readonly fieldWidthMd = IVAP_FIELD_WIDTH_FILTER_MD;
  readonly viewToggleOptions = IVAP_VIEW_LIST_GRID;

  private cameraService = inject(CameraService);
  private pipelineService = inject(PipelineService);
  private tokenService = inject(TokenService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private router = inject(Router);
  private destroyRef = inject(DestroyRef);
  private authService = inject(AuthService);

  cameras = signal<CameraResponse[]>([]);
  currentUser = signal<UserResponse | null>(null);
  cameraSearchQuery = signal('');
  cameraProtocolFilter = signal<string>('');
  cameraStatusFilter = signal<'all' | 'active' | 'inactive'>('all');
  cameraConnectivityFilter = signal<'all' | 'online' | 'offline'>('all');

  totalCameras = signal(0);
  pageIndex = signal(0);
  pageSize = signal(20);

  private searchSubject = new Subject<string>();

  cameraStatus = signal<Map<string, CameraPingResult | null | 'pinging'>>(new Map());
  pipelineStatsByCamera = signal<Record<string, CameraPipelineStats>>({});
  pingLoading = signal(false);
  loading = signal(false);
  /** True when the last list fetch failed — drives an inline error+retry state
   *  (distinct from the "no cameras yet" empty state). */
  loadError = signal(false);

  protocolOptions = ['rtsp', 'rtmp', 'http', 'gb28181', 'browser', 'file'];

  filteredCameras = computed(() => {
    const conn = this.cameraConnectivityFilter();
    if (conn === 'all') return this.cameras();
    return this.cameras().filter((cam) => {
      if (!this.canPingCamera(cam)) return false;
      const resolved = this.resolvedConnectivity(cam);
      if (resolved === 'unknown' || resolved === null) return false;
      return conn === 'online' ? resolved === 'online' : resolved === 'offline';
    });
  });

  savedViewFilters = computed(() => ({
    cameraSearchQuery: this.cameraSearchQuery(),
    cameraProtocolFilter: this.cameraProtocolFilter(),
    cameraStatusFilter: this.cameraStatusFilter(),
    cameraConnectivityFilter: this.cameraConnectivityFilter(),
    viewMode: this.viewMode(),
  }));

  canAddCamera = computed(() => {
    const user = this.currentUser();
    const maxCameras = user?.max_cameras;
    if (maxCameras == null) return true;
    return this.totalCameras() < maxCameras;
  });

  quotaText = computed(() => {
    const user = this.currentUser();
    const maxCameras = user?.max_cameras;
    if (maxCameras == null) return '';
    return `Camera ${this.totalCameras()}/${maxCameras}`;
  });

  viewMode = signal<'table' | 'grid'>(CameraListComponent.resolveInitialViewMode());
  readonly tableId = 'cameras';
  readonly tableColumns: DataTableColumn[] = [
    { id: 'name', labelKey: 'COMMON.NAME', required: true },
    { id: 'rtsp_url', labelKey: 'CAMERAS.STREAM_URL' },
    { id: 'is_active', labelKey: 'COMMON.STATUS' },
    { id: 'actions', labelKey: 'COMMON.ACTIONS', required: true },
  ];
  visibleColumns = signal<string[]>(['name', 'rtsp_url', 'is_active', 'actions']);
  displayedColumns = computed(() => {
    const v = this.visibleColumns();
    if (!v.length) return ['name', 'rtsp_url', 'is_active', 'actions'];
    return ['name', 'rtsp_url', 'is_active', 'actions'].filter(
      (id) => v.includes(id) || id === 'name' || id === 'actions',
    );
  });
  private previewDialogRef: MatDialogRef<CameraPreviewDialogComponent> | null = null;

  ngOnInit(): void {
    this.searchSubject.pipe(
      debounceTime(300),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe((q) => {
      this.cameraSearchQuery.set(q);
      this.pageIndex.set(0);
      this.loadCameras();
    });
    this.authService.getMe().pipe(takeUntilDestroyed(this.destroyRef)).subscribe(user => {
      this.currentUser.set(user);
    });
    this.loadPipelineStats();
    this.loadCameras();
  }

  loadPipelineStats(): void {
    this.pipelineService.list().subscribe({
      next: (items) => {
        const m: Record<string, CameraPipelineStats> = {};
        for (const p of items) {
          const cid = p.camera_id;
          if (!cid) continue;
          const cur = m[cid] ?? { total: 0, running: 0 };
          cur.total += 1;
          if (p.status === 'running') cur.running += 1;
          m[cid] = cur;
        }
        this.pipelineStatsByCamera.set(m);
      },
    });
  }

  loadCameras(): void {
    const q = this.cameraSearchQuery().trim();
    const proto = this.cameraProtocolFilter();
    const st = this.cameraStatusFilter();
    const isActive = st === 'active' ? true : st === 'inactive' ? false : undefined;

    this.loading.set(true);
    this.loadError.set(false);
    this.cameraService.listPaged({
      skip: this.pageIndex() * this.pageSize(),
      limit: this.pageSize(),
      q: q || undefined,
      protocol: proto || undefined,
      is_active: isActive,
    }).subscribe({
      next: (data) => {
        this.cameras.set(data.items);
        this.totalCameras.set(data.total);
        this.cameraStatus.set(new Map());
        this.loading.set(false);
        if (data.items.some((c) => this.canPingCamera(c))) {
          queueMicrotask(() => this.pingAll());
        }
      },
      error: (err) => {
        this.loading.set(false);
        this.loadError.set(true);
        this.toastr.error(
          err.error?.detail || this.translate.instant('TOAST.CAMERA_LOAD_FAIL'),
          this.translate.instant('TOAST.ERROR'),
        );
      },
    });
  }

  canPingCamera(cam: CameraResponse): boolean {
    const p = (cam.protocol || '').toLowerCase();
    return p !== 'browser' && p !== 'file';
  }

  pingCamera(cam: CameraResponse): void {
    if (!this.canPingCamera(cam)) return;
    const companyId = this.tokenService.getCompanyId() ?? undefined;
    this.cameraStatus.update((map) => {
      const next = new Map(map);
      next.set(cam.id, 'pinging');
      return next;
    });
    this.cameraService.ping(cam.id, companyId).subscribe({
      next: (result) => {
        this.cameraStatus.update((map) => {
          const next = new Map(map);
          next.set(cam.id, result);
          return next;
        });
        this.cameras.update((list) =>
          list.map((c) =>
            c.id === cam.id
              ? {
                  ...c,
                  connectivity_status: result.online ? 'online' : 'offline',
                  last_ping_latency_ms: result.latency_ms ?? null,
                  last_ping_at: new Date().toISOString(),
                }
              : c,
          ),
        );
      },
      error: () => {
        this.cameraStatus.update((map) => {
          const next = new Map(map);
          next.set(cam.id, { online: false, latency_ms: null });
          return next;
        });
      },
    });
  }

  pingAll(): void {
    const cameras = this.cameras().filter((c) => this.canPingCamera(c));
    if (!cameras.length || this.pingLoading()) return;
    this.pingLoading.set(true);
    cameras.forEach((cam) => this.pingCamera(cam));
    setTimeout(() => this.pingLoading.set(false), 4500);
  }

  getPingStatus(camId: string): CameraPingResult | null | 'pinging' {
    return this.cameraStatus().get(camId) ?? null;
  }

  resolvedConnectivity(cam: CameraResponse): 'online' | 'offline' | 'unknown' | null {
    const ps = this.getPingStatus(cam.id);
    if (ps === 'pinging') return null;
    if (ps && typeof ps === 'object') return ps.online ? 'online' : 'offline';
    const st = (cam.connectivity_status || 'unknown').toLowerCase();
    if (st === 'online') return 'online';
    if (st === 'offline') return 'offline';
    return 'unknown';
  }

  connectivityIndicator(cam: CameraResponse): { status: PingStatus; latencyMs?: number | null } {
    const ps = this.getPingStatus(cam.id);
    if (ps === 'pinging') return { status: 'pinging' };
    if (ps && typeof ps === 'object') {
      return { status: ps.online ? 'online' : 'offline', latencyMs: ps.latency_ms };
    }
    const resolved = this.resolvedConnectivity(cam);
    if (resolved === 'online') {
      return { status: 'online', latencyMs: cam.last_ping_latency_ms };
    }
    if (resolved === 'offline') {
      return { status: 'offline', latencyMs: cam.last_ping_latency_ms };
    }
    return { status: 'unknown' };
  }

  pipelineStats(camId: string): CameraPipelineStats | null {
    return this.pipelineStatsByCamera()[camId] ?? null;
  }

  openDialog(camera?: CameraResponse): void {
    this.dialog
      .open(CameraDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data: camera ?? null })
      .afterClosed()
      .subscribe((result) => {
        if (result) {
          this.loadPipelineStats();
          this.loadCameras();
        }
      });
  }

  private static resolveInitialViewMode(): 'table' | 'grid' {
    const saved = localStorage.getItem('camera_view_mode');
    if (saved === 'table' || saved === 'grid') return saved;
    if (typeof window !== 'undefined' && window.matchMedia('(max-width: 639px)').matches) {
      return 'grid';
    }
    return 'table';
  }

  onViewModeChange(value: string): void {
    const mode = value as 'table' | 'grid';
    this.viewMode.set(mode);
    localStorage.setItem('camera_view_mode', mode);
  }

  isDirectHttpCamera(cam: CameraResponse): boolean {
    return isDirectHttpPlayableStream(cam.stream_url, cam.protocol);
  }

  cameraPreviewImageUrl(cam: CameraResponse): string | null {
    return resolveApiMediaUrl(cam.preview_image_url);
  }

  isCameraPreviewOffline(cam: CameraResponse): boolean {
    if (!cam.is_active) return true;
    const ps = this.getPingStatus(cam.id);
    if (ps && ps !== 'pinging' && typeof ps === 'object' && !ps.online) return true;
    return false;
  }

  truncateStreamUrl(url: string | null | undefined, max = 44): string {
    if (!url?.trim()) return '—';
    const t = url.trim();
    return t.length <= max ? t : `${t.slice(0, max)}…`;
  }

  copyStreamUrl(url: string, ev: Event): void {
    ev.stopPropagation();
    ev.preventDefault();
    void navigator.clipboard.writeText(url).then(() => {
      this.toastr.success(
        this.translate.instant('CAMERAS.STREAM_URL_COPIED'),
        this.translate.instant('CAMERAS.TITLE'),
      );
    });
  }

  onCameraSearchInput(ev: Event): void {
    this.searchSubject.next((ev.target as HTMLInputElement).value);
  }

  applySavedViewFilters(f: Record<string, unknown>): void {
    const q = typeof f['cameraSearchQuery'] === 'string' ? f['cameraSearchQuery'] : '';
    this.cameraSearchQuery.set(q);
    this.cameraProtocolFilter.set(
      typeof f['cameraProtocolFilter'] === 'string' ? f['cameraProtocolFilter'] : '',
    );
    const status = f['cameraStatusFilter'];
    if (status === 'all' || status === 'active' || status === 'inactive') {
      this.cameraStatusFilter.set(status);
    }
    const conn = f['cameraConnectivityFilter'];
    if (conn === 'all' || conn === 'online' || conn === 'offline') {
      this.cameraConnectivityFilter.set(conn);
    }
    const vm = f['viewMode'];
    if (vm === 'table' || vm === 'grid') {
      this.viewMode.set(vm);
      localStorage.setItem('camera_view_mode', vm);
    }
    this.pageIndex.set(0);
    this.loadCameras();
  }

  onFilterChange(): void {
    this.pageIndex.set(0);
    this.loadCameras();
  }

  onPageChange(ev: PageEvent): void {
    this.pageIndex.set(ev.pageIndex);
    this.pageSize.set(ev.pageSize);
    this.loadCameras();
  }

  openPreviewDialog(cam: CameraResponse, ev?: Event): void {
    ev?.stopPropagation();
    ev?.preventDefault();
    this.previewDialogRef?.close();
    const ref = this.dialog.open(CameraPreviewDialogComponent, {
      ...APP_M3_DIALOG_DEFAULTS,
      data: cam,
    });
    this.previewDialogRef = ref;
    ref.afterClosed().subscribe(() => {
      if (this.previewDialogRef === ref) {
        this.previewDialogRef = null;
      }
    });
  }

  openPipelinesForCamera(cam: CameraResponse, ev?: Event): void {
    ev?.stopPropagation();
    ev?.preventDefault();
    void this.router.navigate(['/app/pipelines'], {
      queryParams: { camera_id: cam.id },
    });
  }

  deleteCamera(id: string): void {
    const data: ConfirmDialogData = {
      title: this.translate.instant('CONFIRM_DIALOG.DELETE_CAMERA_TITLE'),
      message: this.translate.instant('CONFIRM_DIALOG.DELETE_CAMERA_MESSAGE'),
      confirmText: this.translate.instant('CONFIRM_DIALOG.BTN_DELETE'),
      cancelText: this.translate.instant('CONFIRM_DIALOG.BTN_CANCEL'),
      color: 'warn',
      icon: 'delete_forever',
    };
    this.dialog
      .open(ConfirmDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data })
      .afterClosed()
      .subscribe((confirmed) => {
        if (!confirmed) return;
        this.cameraService.delete(id).subscribe({
          next: () => {
            this.toastr.success(
              this.translate.instant('TOAST.CAMERA_DELETED'),
              this.translate.instant('TOAST.SUCCESS'),
            );
            this.loadPipelineStats();
            this.loadCameras();
          },
          error: (err) =>
            this.toastr.error(
              err.error?.detail || this.translate.instant('TOAST.CAMERA_DELETE_FAIL'),
              this.translate.instant('TOAST.ERROR'),
            ),
        });
      });
  }
}

