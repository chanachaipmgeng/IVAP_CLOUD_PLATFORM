import { Component, computed, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { SlicePipe } from '@angular/common';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { MatTableModule } from '@angular/material/table';
import { MatSortModule, Sort } from '@angular/material/sort';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { PageEvent } from '@angular/material/paginator';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatMenuModule } from '@angular/material/menu';
import { MatSelectModule } from '@angular/material/select';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { forkJoin, interval, Observable, of, Subject } from 'rxjs';
import { debounceTime, distinctUntilChanged, filter, map } from 'rxjs/operators';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { PipelineService } from '@app/core/services/pipeline.service';
import { CameraService, CameraPingResult } from '@app/core/services/camera.service';
import { WebSocketService } from '@app/core/services/websocket.service';
import { ExportService } from '@app/core/services/export.service';
import { CameraResponse, LocationResponse, PipelineListSummary, PipelineResponse } from '@app/core/models';
import { PipelinePreset } from '@app/core/services/pipeline.service';
import { resolveApiMediaUrl } from '@app/core/utils/api-media-url';
import { TokenService } from '@app/core/services/token.service';
import { LocationService } from '@app/core/services/location.service';
// Type-only import — the heavy PipelineDialogComponent (1700+ lines, pulls in
// DecisionFlow etc.) is dynamically imported in openDialog() so it lands in its
// own lazy chunk instead of bloating the initial pipelines-page bundle.
import type { PipelineDialogData } from './pipeline-dialog.component';
import { ConfirmDialogComponent, ConfirmDialogData } from '@app/shared/components/confirm-dialog/confirm-dialog.component';
import { PresetCameraSelectDialogComponent, PresetCameraSelectDialogData, PresetCameraSelectDialogResult } from './preset-camera-select-dialog.component';
import { AppBadgeComponent } from '@app/shared/components/app-badge/app-badge.component';
import { SkeletonLoaderComponent } from '@app/shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '@app/shared/components/empty-state/empty-state.component';
import {
  DataTableColumn,
  DataTableToolbarComponent,
} from '@app/shared/components/data-table-toolbar/data-table-toolbar.component';
import { PingIndicatorComponent } from '@app/shared/components/ping-indicator/ping-indicator.component';
import { PipelineGridLiveThumbComponent } from './pipeline-grid-live-thumb.component';
import { SavedViewsBarComponent } from '@app/shared/components/saved-views-bar/saved-views-bar.component';
import { ViewToggleComponent } from '@app/shared/components/view-toggle/view-toggle.component';
import { IVAP_VIEW_TABLE_GRID } from '@app/shared/components/view-toggle/view-toggle.presets';
import { IvapPaginatorComponent } from '@app/shared/components/ivap-paginator/ivap-paginator.component';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import {
  IVAP_FIELD_WIDTH_FILTER_MD,
  IVAP_FIELD_WIDTH_FILTER_SEARCH_SM_MAX,
  IVAP_FIELD_WIDTH_FILTER_SM,
  IVAP_FIELD_WIDTH_SORT,
} from '@app/shared/components/ivap-form-field/ivap-form-field.constants';
import {
  pipelineFpsLabel,
  pipelineHasSchedule,
  pipelineRoiKind,
  PipelineRoiKind,
} from './pipeline-config-ui';
import { SetupChecklistComponent } from '@app/shared/components/setup-checklist/setup-checklist.component';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';
import { KpiGridComponent } from '@app/shared/components/kpi-grid/kpi-grid.component';
import { StatisticsCardComponent } from '@app/shared/components/statistics-card/statistics-card.component';

type PipelineTriFilter = 'all' | 'yes' | 'no';

@Component({
  selector: 'app-pipeline-list',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    SlicePipe,
    RouterLink,
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatChipsModule,
    MatTooltipModule,
    MatSortModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonToggleModule,
    MatMenuModule,
    MatSelectModule,
    MatCheckboxModule,
    MatProgressSpinnerModule,
    TranslateModule,
    MatProgressBarModule,
    AppBadgeComponent,
    SkeletonLoaderComponent,
    EmptyStateComponent,
    DataTableToolbarComponent,
    PingIndicatorComponent,
    PipelineGridLiveThumbComponent,
    SavedViewsBarComponent,
    ViewToggleComponent,
    IvapPaginatorComponent,
    MatFormFieldModule,
    IvapFormFieldDirective,
    SetupChecklistComponent,
    PageHeaderComponent,
    KpiGridComponent,
    StatisticsCardComponent,
  ],
  templateUrl: './pipeline-list.component.html',
})
export class PipelineListComponent implements OnInit {
  readonly fieldWidthSearchSmMax = IVAP_FIELD_WIDTH_FILTER_SEARCH_SM_MAX;
  readonly fieldWidthSort = IVAP_FIELD_WIDTH_SORT;
  readonly fieldWidthFilterMd = IVAP_FIELD_WIDTH_FILTER_MD;
  readonly fieldWidthFilterSm = IVAP_FIELD_WIDTH_FILTER_SM;
  readonly viewToggleOptions = IVAP_VIEW_TABLE_GRID;

  private pipelineService = inject(PipelineService);
  private cameraService = inject(CameraService);
  private wsService = inject(WebSocketService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private destroyRef = inject(DestroyRef);
  private tokenService = inject(TokenService);
  private locationService = inject(LocationService);
  private translate = inject(TranslateService);
  private exportService = inject(ExportService);

  pipelines = signal<PipelineResponse[]>([]);
  healthById = signal<Record<string, boolean>>({});

  readonly tableId = 'pipelines';
  readonly tableColumns: DataTableColumn[] = [
    { id: 'select', labelKey: 'BULK.SELECT_ALL', required: true },
    { id: 'pipeline', labelKey: 'PIPELINES.COL_PIPELINE', required: true },
    { id: 'stream', labelKey: 'PIPELINES.COL_STREAM' },
    { id: 'location', labelKey: 'PIPELINES.COL_LOCATION' },
    { id: 'status', labelKey: 'PIPELINES.COL_STATUS' },
    { id: 'actions', labelKey: 'PIPELINES.COL_ACTIONS', required: true },
  ];
  visibleColumns = signal<string[]>(['pipeline', 'stream', 'location', 'status', 'actions']);
  displayedColumns = computed(() => {
    const v = this.visibleColumns();
    const all = ['select', 'pipeline', 'stream', 'location', 'status', 'actions'];
    if (!v.length) return all;
    return all.filter(
      (id) => id === 'select' || id === 'pipeline' || id === 'actions' || v.includes(id),
    );
  });

  selectedIds = signal<Set<string>>(new Set());
  /** When true, bulk actions target all rows matching current filters (up to export cap). */
  selectAllMatching = signal(false);
  bulkLoading = signal(false);
  exportLoading = signal(false);

  isAllSelected = computed(() => {
    if (this.selectAllMatching()) return this.pipelines().length > 0;
    const rows = this.pipelines();
    const ids = this.selectedIds();
    return rows.length > 0 && rows.every((p) => ids.has(p.id));
  });

  isIndeterminate = computed(() => {
    if (this.selectAllMatching()) return false;
    const rows = this.pipelines();
    const ids = this.selectedIds();
    const n = rows.filter((p) => ids.has(p.id)).length;
    return n > 0 && n < rows.length;
  });

  selectedCount = computed(() =>
    this.selectAllMatching() ? this.totalPipelines() : this.selectedIds().size,
  );

  showSelectAllMatchingPrompt = computed(
    () =>
      !this.selectAllMatching() &&
      this.isAllSelected() &&
      this.totalPipelines() > this.pipelines().length &&
      this.pipelines().length > 0,
  );

  /** Max concurrent live WS thumbs on grid cards (current page). */
  private static readonly GRID_LIVE_PREVIEW_LIMIT = 4;
  private static readonly EXPORT_MAX = 500;
  private static readonly BULK_CHUNK = 100;
  private static readonly START_HEALTH_POLL_MS = 3000;
  private static readonly START_HEALTH_TIMEOUT_MS = 120_000;

  /** Local UI transitions while start/stop API + worker health settle. */
  transitionById = signal<Record<string, 'starting' | 'stopping'>>({});
  private startPollTimers = new Map<string, ReturnType<typeof setTimeout>>();
  private startPollStartedAt = new Map<string, number>();

  readonly sortOptions: { id: string; labelKey: string }[] = [
    { id: 'camera_name', labelKey: 'PIPELINES.SORT_CAMERA' },
    { id: 'status', labelKey: 'PIPELINES.COL_STATUS' },
    { id: 'model_name', labelKey: 'PIPELINES.SORT_MODEL' },
    { id: 'created_at', labelKey: 'PIPELINES.SORT_CREATED' },
    { id: 'stream_url', labelKey: 'PIPELINES.COL_STREAM' },
  ];

  totalPipelines = signal(0);
  statusSummary = signal<PipelineListSummary>({ running: 0, stopped: 0, error: 0, total: 0 });
  pageIndex = signal(0);
  pageSize = signal(20);
  loading = signal(false);
  /** True when the last list fetch failed — drives an inline error+retry state
   *  (distinct from the various "empty" states). */
  loadError = signal(false);
  wsConnected = signal(false);

  searchQuery = signal('');
  statusFilter = signal<'all' | 'running' | 'stopped' | 'error'>('all');
  locationFilterId = signal<string | null>(null);
  roiFilter = signal<PipelineTriFilter>('all');
  scheduleFilter = signal<PipelineTriFilter>('all');
  locations = signal<LocationResponse[]>([]);
  rowMenuContext = signal<PipelineResponse | null>(null);
  presets = signal<PipelinePreset[]>([]);
  cameraFilterId = signal<string | null>(null);
  cameraFilterName = signal<string | null>(null);
  cameraFilterDetail = signal<CameraResponse | null>(null);
  cameraFilterPing = signal<CameraPingResult | null | 'pinging'>(null);

  private searchSubject = new Subject<string>();
  private missedPipelineStatus$ = new Subject<void>();
  sortActive = signal('');
  sortDirection = signal<'asc' | 'desc' | ''>('');

  viewMode = signal<'table' | 'grid'>(PipelineListComponent.resolveInitialViewMode());
  cameraPreviewById = signal<Record<string, string | null>>({});

  runningCount = computed(() => this.statusSummary().running);
  stoppedCount = computed(() => this.statusSummary().stopped);
  errorCount = computed(() => this.statusSummary().error);

  hasActiveListFilters = computed(
    () =>
      Boolean(this.searchQuery().trim()) ||
      this.statusFilter() !== 'all' ||
      Boolean(this.cameraFilterId()) ||
      Boolean(this.locationFilterId()) ||
      this.roiFilter() !== 'all' ||
      this.scheduleFilter() !== 'all',
  );

  savedViewFilters = computed(() => ({
    searchQuery: this.searchQuery(),
    statusFilter: this.statusFilter(),
    cameraFilterId: this.cameraFilterId() ?? '',
    locationFilterId: this.locationFilterId() ?? '',
    roiFilter: this.roiFilter(),
    scheduleFilter: this.scheduleFilter(),
    sortActive: this.sortActive(),
    sortDirection: this.sortDirection(),
    viewMode: this.viewMode(),
  }));

  showNoMatchEmpty = computed(
    () => !this.loading() && this.pipelines().length === 0 && this.hasActiveListFilters(),
  );

  gridLivePreviewIds = computed(() =>
    this.pipelines()
      .filter((p) => p.status === 'running')
      .slice(0, PipelineListComponent.GRID_LIVE_PREVIEW_LIMIT)
      .map((p) => p.id),
  );

  gridSortField = computed(() => this.sortActive() || 'camera_name');

  primaryLabel(row: PipelineResponse): string {
    if (row.display_name?.trim()) return row.display_name.trim();
    if (row.name?.trim()) return row.name.trim();
    if (row.camera_name && row.model_name) {
      return `${row.camera_name} → ${row.model_name}`;
    }
    if (row.camera_name) return row.camera_name;
    if (row.model_name) return row.model_name;
    return row.id;
  }

  gridPreviewMode(row: PipelineResponse): 'live' | 'snapshot' | 'none' {
    if (row.status !== 'running') return 'none';
    if (this.showGridLivePreview(row)) return 'live';
    return 'snapshot';
  }

  openRowMenu(row: PipelineResponse): void {
    this.rowMenuContext.set(row);
  }

  private static resolveInitialViewMode(): 'table' | 'grid' {
    const saved = localStorage.getItem('pipeline_view_mode');
    if (saved === 'table' || saved === 'grid') return saved;
    if (typeof window !== 'undefined' && window.matchMedia('(max-width: 639px)').matches) {
      return 'grid';
    }
    return 'table';
  }

  private triFilterParam(value: PipelineTriFilter): boolean | undefined {
    if (value === 'yes') return true;
    if (value === 'no') return false;
    return undefined;
  }

  truncateUrl(url: string | null | undefined, max = 44): string {
    if (!url) return '—';
    const t = url.trim();
    if (t.length <= max) return t;
    return `${t.slice(0, max)}\u2026`;
  }

  roiKind(row: PipelineResponse): PipelineRoiKind {
    return pipelineRoiKind(row.ai_config);
  }

  hasSchedule(row: PipelineResponse): boolean {
    return pipelineHasSchedule(row.ai_config);
  }

  fpsLabel(row: PipelineResponse): string | null {
    return pipelineFpsLabel(row.ai_config);
  }

  onViewModeChange(value: string): void {
    const mode = (value === 'grid' ? 'grid' : 'table') as 'table' | 'grid';
    this.viewMode.set(mode);
    localStorage.setItem('pipeline_view_mode', mode);
  }

  cameraPreviewUrl(cameraId: string | null | undefined): string | null {
    if (!cameraId) return null;
    return resolveApiMediaUrl(this.cameraPreviewById()[cameraId] ?? null);
  }

  showGridLivePreview(row: PipelineResponse): boolean {
    return (
      row.status === 'running' &&
      !this.transitionKind(row.id) &&
      this.gridLivePreviewIds().includes(row.id)
    );
  }

  transitionKind(id: string): 'starting' | 'stopping' | null {
    return this.transitionById()[id] ?? null;
  }

  isRowBusy(id: string): boolean {
    return !!this.transitionById()[id];
  }

  isRowLiveReady(row: PipelineResponse): boolean {
    return row.status === 'running' && !this.isRowBusy(row.id);
  }

  errorDetail(row: PipelineResponse): string {
    const msg = row.last_error_message?.trim();
    return msg || this.translate.instant('PIPELINES.ERROR_HINT');
  }

  private setTransition(id: string, kind: 'starting' | 'stopping' | null): void {
    this.transitionById.update((m) => {
      const next = { ...m };
      if (kind) next[id] = kind;
      else delete next[id];
      return next;
    });
  }

  private clearStartPoll(id: string): void {
    const timer = this.startPollTimers.get(id);
    if (timer) {
      clearTimeout(timer);
      this.startPollTimers.delete(id);
    }
    this.startPollStartedAt.delete(id);
  }

  private finishStartPoll(id: string, healthy: boolean): void {
    this.clearStartPoll(id);
    this.setTransition(id, null);
    this.loadPipelines();
    if (healthy) {
      this.toastr.success(
        this.translate.instant('PIPELINES.WORKER_READY'),
        this.translate.instant('TOAST.SUCCESS'),
      );
    } else {
      this.toastr.warning(
        this.translate.instant('PIPELINES.START_WORKER_TIMEOUT'),
        this.translate.instant('PIPELINES.TITLE'),
      );
    }
  }

  private pollUntilWorkerReady(id: string): void {
    this.clearStartPoll(id);
    this.startPollStartedAt.set(id, Date.now());
    const companyId = this.tokenService.getCompanyId() ?? undefined;

    const pollOnce = (): void => {
      const startedAt = this.startPollStartedAt.get(id) ?? Date.now();
      if (Date.now() - startedAt >= PipelineListComponent.START_HEALTH_TIMEOUT_MS) {
        this.finishStartPoll(id, false);
        return;
      }
      this.pipelineService.getHealth(id, companyId).subscribe({
        next: (h) => {
          if (h.db_status === 'error') {
            this.finishStartPoll(id, false);
            return;
          }
          // Worker confirms ``running`` after the first frame (+ heartbeat).
          if (h.db_status === 'running' && h.worker_heartbeat) {
            this.healthById.update((m) => ({ ...m, [id]: true }));
            this.finishStartPoll(id, true);
            return;
          }
          const timer = setTimeout(pollOnce, PipelineListComponent.START_HEALTH_POLL_MS);
          this.startPollTimers.set(id, timer);
        },
        error: () => this.finishStartPoll(id, false),
      });
    };

    const timer = setTimeout(pollOnce, PipelineListComponent.START_HEALTH_POLL_MS);
    this.startPollTimers.set(id, timer);
  }

  /**
   * Browser cameras only produce frames while their Live page is open, and the
   * worker flips ``starting`` → ``running`` on the first frame. Polling health
   * would always time out, so prompt for the Live page instead.
   */
  private promptOpenLiveForBrowserCamera(id: string): void {
    this.setTransition(id, null);
    this.loadPipelines();
    const data: ConfirmDialogData = {
      title: this.translate.instant('PIPELINES.BROWSER_START_TITLE'),
      message: this.translate.instant('PIPELINES.BROWSER_START_MSG'),
      confirmText: this.translate.instant('PIPELINES.VIEW_LIVE'),
      cancelText: this.translate.instant('CONFIRM_DIALOG.BTN_CANCEL'),
      color: 'primary',
      icon: 'photo_camera',
    };
    this.dialog
      .open(ConfirmDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data })
      .afterClosed()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((confirmed) => {
        if (!confirmed) return;
        void this.router.navigate(['/app', 'live', id], { queryParamsHandling: 'merge' });
      });
  }

  private beginStart(id: string): void {
    if (this.isRowBusy(id)) return;
    this.setTransition(id, 'starting');
    const companyId = this.tokenService.getCompanyId() ?? undefined;
    this.pipelineService.start(id, companyId).subscribe({
      next: (updated) => {
        this.pipelines.update((list) => list.map((p) => (p.id === id ? updated : p)));
        this.toastr.info(
          this.translate.instant('TOAST.PIPELINE_START_SENT'),
          this.translate.instant('PIPELINES.TITLE'),
        );
        const protocol = (
          updated.camera_protocol ??
          this.pipelines().find((p) => p.id === id)?.camera_protocol ??
          ''
        ).toLowerCase();
        if (protocol === 'browser') {
          this.promptOpenLiveForBrowserCamera(id);
          return;
        }
        this.pollUntilWorkerReady(id);
      },
      error: (err) => {
        this.setTransition(id, null);
        this.loadPipelines();
        this.toastr.error(
          err.error?.detail || this.translate.instant('TOAST.PIPELINE_START_FAIL'),
          this.translate.instant('TOAST.ERROR'),
        );
      },
    });
  }

  canPingFilterCamera(cam: CameraResponse | null): boolean {
    if (!cam) return false;
    const p = (cam.protocol ?? '').toLowerCase();
    return p !== 'browser' && p !== 'file';
  }

  onGridSortFieldChange(field: string): void {
    if (this.sortActive() === field) {
      this.sortDirection.update((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      this.sortActive.set(field);
      this.sortDirection.set('asc');
    }
    this.pageIndex.set(0);
    this.loadPipelines();
  }

  toggleGridSortDirection(): void {
    this.sortDirection.update((d) => (d === 'asc' ? 'desc' : 'asc'));
    this.pageIndex.set(0);
    this.loadPipelines();
  }

  loadPresets(): void {
    this.pipelineService.getPresets().subscribe({
      next: (data) => this.presets.set(data),
      error: (err) => this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR')),
    });
  }

  private loadLocations(): void {
    const companyId = this.tokenService.getCompanyId() ?? undefined;
    this.locationService.list(companyId).subscribe({
      next: (items) => this.locations.set(items),
      error: () => this.locations.set([]),
    });
  }

  private loadCameraPreviews(): void {
    this.cameraService.list().subscribe({
      next: (cams) => {
        const map: Record<string, string | null> = {};
        for (const c of cams) {
          map[c.id] = c.preview_image_url ?? null;
        }
        this.cameraPreviewById.set(map);
      },
      error: () => undefined,
    });
  }

  ngOnInit(): void {
    this.destroyRef.onDestroy(() => {
      for (const timer of this.startPollTimers.values()) {
        clearTimeout(timer);
      }
      this.startPollTimers.clear();
      this.startPollStartedAt.clear();
    });

    const camId = this.route.snapshot.queryParamMap.get('camera_id')?.trim();
    if (camId) {
      this.cameraFilterId.set(camId);
      this.loadCameraFilterDetail(camId);
    }
    this.loadPipelines();
    this.loadPresets();
    this.loadLocations();
    this.loadCameraPreviews();
    this._subscribeRealtimeStatus();
    this.missedPipelineStatus$
      .pipe(debounceTime(400), takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.loadPipelines());
    this.wsService.wsReconnected$
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => {
        this.wsConnected.set(true);
        this.loadPipelines();
      });
    interval(45_000)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.refreshHealthForRunning(this.pipelines()));

    this.searchSubject.pipe(
      debounceTime(300),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe((q) => {
      this.searchQuery.set(q);
      this.selectAllMatching.set(false);
      this.pageIndex.set(0);
      this.loadPipelines();
    });

    this._subscribePipelineStatus();

    this.route.queryParamMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((q) => {
      const id = q.get('camera_id')?.trim() || null;
      if (id !== this.cameraFilterId()) {
        this.cameraFilterId.set(id);
        this.pageIndex.set(0);
        if (id) {
          this.loadCameraFilterDetail(id);
        } else {
          this.cameraFilterDetail.set(null);
          this.cameraFilterName.set(null);
          this.cameraFilterPing.set(null);
        }
        this.loadPipelines();
      }
    });
  }

  private loadCameraFilterDetail(cameraId: string): void {
    this.cameraFilterPing.set('pinging');
    this.cameraService.getById(cameraId).subscribe({
      next: (cam) => {
        this.cameraFilterDetail.set(cam);
        this.cameraFilterName.set(cam.name);
        if (this.canPingFilterCamera(cam)) {
          this.cameraService.ping(cam.id).subscribe({
            next: (r) => this.cameraFilterPing.set(r),
            error: () => this.cameraFilterPing.set(null),
          });
        } else {
          this.cameraFilterPing.set(null);
        }
      },
      error: () => {
        this.cameraFilterDetail.set(null);
        this.cameraFilterPing.set(null);
      },
    });
  }

  onSearchInput(event: Event): void {
    this.searchSubject.next((event.target as HTMLInputElement).value);
  }

  onLocationFilterChange(value: string): void {
    this.locationFilterId.set(value || null);
    this.selectAllMatching.set(false);
    this.pageIndex.set(0);
    this.loadPipelines();
  }

  onRoiFilterChange(value: PipelineTriFilter): void {
    this.roiFilter.set(value);
    this.selectAllMatching.set(false);
    this.pageIndex.set(0);
    this.loadPipelines();
  }

  onScheduleFilterChange(value: PipelineTriFilter): void {
    this.scheduleFilter.set(value);
    this.selectAllMatching.set(false);
    this.pageIndex.set(0);
    this.loadPipelines();
  }

  filterByStatusChip(status: 'running' | 'stopped' | 'error'): void {
    const next = this.statusFilter() === status ? 'all' : status;
    this.statusFilter.set(next);
    this.pageIndex.set(0);
    this.loadPipelines();
  }

  isStatChipActive(status: 'running' | 'stopped' | 'error'): boolean {
    return this.statusFilter() === status;
  }

  toggleSelectAll(): void {
    if (this.isAllSelected()) {
      this.selectedIds.set(new Set());
      this.selectAllMatching.set(false);
    } else {
      this.selectedIds.set(new Set(this.pipelines().map((p) => p.id)));
      this.selectAllMatching.set(false);
    }
  }

  selectAllMatchingFilters(): void {
    this.selectAllMatching.set(true);
    this.selectedIds.set(new Set(this.pipelines().map((p) => p.id)));
  }

  clearSelection(): void {
    this.selectedIds.set(new Set());
    this.selectAllMatching.set(false);
  }

  exportPipelinesCsv(): void {
    this.exportPipelines('csv');
  }

  exportPipelinesExcel(): void {
    this.exportPipelines('excel');
  }

  private exportPipelines(format: 'csv' | 'excel'): void {
    if (this.exportLoading()) return;
    this.exportLoading.set(true);
    this.fetchMatchingPipelines(PipelineListComponent.EXPORT_MAX).subscribe({
      next: (items) => {
        this.exportLoading.set(false);
        if (!items.length) {
          this.toastr.info(
            this.translate.instant('PIPELINES.EXPORT_EMPTY'),
            this.translate.instant('PIPELINES.TITLE'),
          );
          return;
        }
        const rows = this.buildPipelineExportRows(items);
        const stamp = new Date().toISOString().slice(0, 10);
        const filename = `pipelines-${stamp}`;
        if (format === 'csv') {
          this.exportService.exportToCsv(rows, filename);
        } else {
          this.exportService.exportToExcel(rows, filename, 'Pipelines');
        }
        const msgKey =
          format === 'csv' ? 'PIPELINES.EXPORT_CSV_DONE' : 'PIPELINES.EXPORT_EXCEL_DONE';
        this.toastr.success(
          this.translate.instant(msgKey, { n: items.length }),
          this.translate.instant('PIPELINES.TITLE'),
        );
      },
      error: () => {
        this.exportLoading.set(false);
        const msgKey =
          format === 'csv' ? 'PIPELINES.EXPORT_CSV_FAIL' : 'PIPELINES.EXPORT_EXCEL_FAIL';
        this.toastr.error(
          this.translate.instant(msgKey),
          this.translate.instant('TOAST.ERROR'),
        );
      },
    });
  }

  private buildPipelineExportRows(items: PipelineResponse[]): Record<string, unknown>[] {
    return items.map((p) => ({
      id: p.id,
      camera: p.camera_name ?? '',
      model: p.model_name ?? '',
      status: p.status,
      protocol: p.camera_protocol ?? '',
      stream_url: p.camera_stream_url ?? '',
      location: p.location_name ?? '',
      roi: this.roiKind(p) ?? '',
      schedule: this.hasSchedule(p) ? 'yes' : 'no',
      fps: this.fpsLabel(p) ?? '',
      created_at: p.created_at,
    }));
  }

  openPresetDialog(preset: PipelinePreset) {
    if (preset.catalog_ready === false) {
      this.toastr.warning(
        this.translate.instant('PIPELINES.PRESET_NOT_READY'),
        this.translate.instant('TOAST.WARNING'),
      );
      return;
    }
    this.cameraService.list().subscribe({
      next: (camerasList) => {
        if (camerasList.length === 0) {
          this.toastr.warning(
            this.translate.instant('PIPELINES.DIALOG.ERR_REQUIRED_CAMERA'),
            this.translate.instant('TOAST.WARNING'),
          );
          return;
        }

        const ref = this.dialog.open<
          PresetCameraSelectDialogComponent,
          PresetCameraSelectDialogData,
          PresetCameraSelectDialogResult | null
        >(PresetCameraSelectDialogComponent, {
          ...APP_M3_DIALOG_DEFAULTS,
          data: { presetName: preset.name, cameras: camerasList },
        });
        ref.afterClosed().subscribe((result) => {
          if (!result?.cameraId) return;
          this.pipelineService.createFromPreset({
            preset_code: preset.preset_code,
            camera_id: result.cameraId,
            name: result.name ?? undefined,
          }).subscribe({
            next: (created) => {
              this.toastr.success(
                this.translate.instant('PIPELINES.PRESET_CREATED_OPEN_ROI'),
                this.translate.instant('TOAST.SUCCESS'),
              );
              this.loadPipelines();
              void this.openDialog(created, { focusRoi: true });
            },
            error: () => this.toastr.error(
              this.translate.instant('PIPELINES.PRESET_CREATE_FAIL'),
              this.translate.instant('TOAST.ERROR'),
            ),
          });
        });
      },
      error: () => this.toastr.error(
        this.translate.instant('TOAST.CAMERA_LOAD_FAIL'),
        this.translate.instant('TOAST.ERROR'),
      ),
    });
  }

  private listFilterOpts(extra?: { skip?: number; limit?: number }) {
    const sortBy = this.sortActive() && this.sortDirection() ? this.sortActive() : undefined;
    return {
      skip: extra?.skip ?? 0,
      limit: extra?.limit,
      q: this.searchQuery().trim() || undefined,
      status: this.statusFilter() === 'all' ? undefined : this.statusFilter(),
      camera_id: this.cameraFilterId() ?? undefined,
      location_id: this.locationFilterId() ?? undefined,
      has_roi: this.triFilterParam(this.roiFilter()),
      has_schedule: this.triFilterParam(this.scheduleFilter()),
      sort_by: sortBy,
      sort_dir: this.sortDirection() || undefined,
    };
  }

  private fetchMatchingPipelines(
    max = PipelineListComponent.EXPORT_MAX,
  ): Observable<PipelineResponse[]> {
    const total = this.totalPipelines();
    if (total <= 0) return of([]);
    return this.pipelineService
      .listPaged({ ...this.listFilterOpts(), limit: Math.min(total, max) })
      .pipe(map((r) => r.items));
  }

  private getBulkTargetRows(): Observable<PipelineResponse[]> {
    if (this.selectAllMatching()) {
      return this.fetchMatchingPipelines(PipelineListComponent.EXPORT_MAX);
    }
    const ids = this.selectedIds();
    return of(this.pipelines().filter((p) => ids.has(p.id)));
  }

  private chunkIds(ids: string[], size: number): string[][] {
    const chunks: string[][] = [];
    for (let i = 0; i < ids.length; i += size) {
      chunks.push(ids.slice(i, i + size));
    }
    return chunks;
  }

  toggleSelectRow(id: string): void {
    this.selectAllMatching.set(false);
    this.selectedIds.update((set) => {
      const next = new Set(set);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  isRowSelected(id: string): boolean {
    return this.selectAllMatching() || this.selectedIds().has(id);
  }

  bulkStartSelected(): void {
    this.bulkLoading.set(true);
    this.getBulkTargetRows().subscribe({
      next: (rows) => {
        const targets = rows.filter((p) => p.status !== 'running');
        if (!targets.length) {
          this.bulkLoading.set(false);
          this.toastr.info(
            this.translate.instant('PIPELINES.BULK_NONE_START'),
            this.translate.instant('PIPELINES.TITLE'),
          );
          return;
        }
        this.runBulkApi('start', targets.map((p) => p.id));
      },
      error: () => this.bulkLoading.set(false),
    });
  }

  bulkStopSelected(): void {
    this.bulkLoading.set(true);
    this.getBulkTargetRows().subscribe({
      next: (rows) => {
        const targets = rows.filter((p) => p.status === 'running');
        if (!targets.length) {
          this.bulkLoading.set(false);
          this.toastr.info(
            this.translate.instant('PIPELINES.BULK_NONE_STOP'),
            this.translate.instant('PIPELINES.TITLE'),
          );
          return;
        }
        this.runBulkApi('stop', targets.map((p) => p.id));
      },
      error: () => this.bulkLoading.set(false),
    });
  }

  bulkDuplicateSelected(): void {
    this.bulkLoading.set(true);
    this.getBulkTargetRows().subscribe({
      next: (rows) => {
        if (!rows.length) {
          this.bulkLoading.set(false);
          return;
        }
        forkJoin(rows.map((row) => this.pipelineService.duplicate(row.id))).subscribe({
          next: (created) => {
            this.bulkLoading.set(false);
            this.clearSelection();
            this.loadPipelines();
            this.toastr.success(
              this.translate.instant('PIPELINES.BULK_DUPLICATE_DONE', { n: created.length }),
              this.translate.instant('TOAST.SUCCESS'),
            );
          },
          error: (err) => {
            this.bulkLoading.set(false);
            this.toastr.error(
              err.error?.detail || this.translate.instant('PIPELINES.DUPLICATE_FAIL'),
              this.translate.instant('TOAST.ERROR'),
            );
          },
        });
      },
      error: () => this.bulkLoading.set(false),
    });
  }

  bulkDeleteSelected(): void {
    this.bulkLoading.set(true);
    this.getBulkTargetRows().subscribe({
      next: (rows) => {
        this.bulkLoading.set(false);
        if (!rows.length) return;
        const runningCount = rows.filter((p) => p.status === 'running').length;
        const data: ConfirmDialogData = {
          title: this.translate.instant('PIPELINES.CONFIRM_BULK_DELETE_TITLE'),
          message: runningCount
            ? this.translate.instant('PIPELINES.CONFIRM_BULK_DELETE_RUNNING', {
                n: rows.length,
                running: runningCount,
              })
            : this.translate.instant('PIPELINES.CONFIRM_BULK_DELETE_MSG', { n: rows.length }),
          confirmText: this.translate.instant('CONFIRM_DIALOG.BTN_DELETE'),
          cancelText: this.translate.instant('CONFIRM_DIALOG.BTN_CANCEL'),
          color: 'warn',
          icon: 'delete_forever',
        };
        this.dialog
          .open(ConfirmDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data })
          .afterClosed()
          .pipe(takeUntilDestroyed(this.destroyRef))
          .subscribe((confirmed) => {
            if (!confirmed) return;
            this.runBulkApi('delete', rows.map((p) => p.id));
          });
      },
      error: () => this.bulkLoading.set(false),
    });
  }

  duplicatePipeline(row: PipelineResponse, ev?: Event): void {
    ev?.stopPropagation();
    this.pipelineService.duplicate(row.id).subscribe({
      next: (created) => {
        this.toastr.success(
          this.translate.instant('PIPELINES.DUPLICATE_OPEN_EDIT'),
          this.translate.instant('TOAST.SUCCESS'),
        );
        this.openDialog(created);
      },
      error: (err) => {
        this.toastr.error(
          err.error?.detail || this.translate.instant('PIPELINES.DUPLICATE_FAIL'),
          this.translate.instant('TOAST.ERROR'),
        );
      },
    });
  }

  private runBulkApi(kind: 'start' | 'stop' | 'delete', ids: string[]): void {
    if (!ids.length) {
      this.bulkLoading.set(false);
      return;
    }
    this.bulkLoading.set(true);
    const chunks = this.chunkIds(ids, PipelineListComponent.BULK_CHUNK);
    const calls = chunks.map((chunk) => {
      if (kind === 'start') return this.pipelineService.bulkStart(chunk);
      if (kind === 'stop') return this.pipelineService.bulkStop(chunk);
      return this.pipelineService.bulkDelete(chunk);
    });
    forkJoin(calls).subscribe({
      next: (results) => {
        const ok = results.reduce((s, r) => s + r.ok, 0);
        const failed = results.reduce((s, r) => s + r.failed, 0);
        this.bulkLoading.set(false);
        this.clearSelection();
        this.loadPipelines();
        if (failed === 0) {
          this.toastr.success(
            this.translate.instant(
              kind === 'start'
                ? 'PIPELINES.BULK_START_DONE'
                : kind === 'stop'
                  ? 'PIPELINES.BULK_STOP_DONE'
                  : 'PIPELINES.BULK_DELETE_DONE',
              { n: ok },
            ),
            this.translate.instant('TOAST.SUCCESS'),
          );
        } else {
          this.toastr.warning(
            this.translate.instant('PIPELINES.BULK_PARTIAL_FAIL', { ok, fail: failed }),
            this.translate.instant('TOAST.ERROR'),
          );
        }
      },
      error: (err) => {
        this.bulkLoading.set(false);
        this.toastr.error(
          err.error?.detail || this.translate.instant('TOAST.ERROR'),
          this.translate.instant('TOAST.ERROR'),
        );
      },
    });
  }

  onSortChange(sort: Sort): void {
    this.sortActive.set(sort.active);
    this.sortDirection.set(sort.direction);
    this.pageIndex.set(0);
    this.loadPipelines();
  }

  private _derivePipelineStatusFromWsEvent(event: Record<string, unknown>): string | null {
    const raw = event['status'];
    if (typeof raw === 'string' && raw.trim()) {
      return raw.trim();
    }
    const et = event['event_type'];
    if (et === 'PIPELINE_STARTED') return 'running';
    if (et === 'PIPELINE_STOPPED') return 'stopped';
    if (et === 'PIPELINE_ERROR') return 'error';
    return null;
  }

  private _subscribeRealtimeStatus(): void {
    this.wsService
      .connectEvents()
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        filter(
          (e) =>
            typeof e['event_type'] === 'string' &&
            (e['event_type'] as string).startsWith('PIPELINE_'),
        ),
      )
      .subscribe({
        next: (event) => {
          this.wsConnected.set(true);
          const pipelineId = event['pipeline_id'] as string | undefined;
          const newStatus = this._derivePipelineStatusFromWsEvent(event);
          if (!pipelineId || !newStatus) return;

          this.pipelines.update((list) => {
            const ix = list.findIndex((p) => p.id === pipelineId);
            if (ix < 0) {
              this.missedPipelineStatus$.next();
              return list;
            }
            return list.map((p) =>
              p.id === pipelineId ? { ...p, status: newStatus } : p,
            );
          });
          this.refreshHealthForRunning(this.pipelines());
        },
        error: () => {
          this.wsConnected.set(false);
          this.loadPipelines();
        },
      });
  }

  private _subscribePipelineStatus(): void {
    this.wsService.connectPipelineStatus().pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe({
      next: (event) => {
        const pipelineId = event['pipeline_id'] as string;
        const eventType = event['event_type'] as string;
        if (!pipelineId) return;

        if (eventType === 'PIPELINE_HEALTH' || eventType === 'MODEL_HEALTH_DEGRADED') {
          const isHealthy =
            eventType === 'PIPELINE_HEALTH' ? Boolean(event['worker_heartbeat']) : false;
          this.healthById.update((h) => ({ ...h, [pipelineId]: isHealthy }));
        } else if (eventType === 'PIPELINE_STOPPED') {
          this.pipelines.update((list) =>
            list.map((p) => (p.id === pipelineId ? { ...p, status: 'stopped' } : p)),
          );
          this.healthById.update((h) => {
            const newH = { ...h };
            delete newH[pipelineId];
            return newH;
          });
        }
      },
    });
  }

  loadPipelines(): void {
    const q = this.searchQuery().trim() || undefined;
    const status = this.statusFilter() === 'all' ? undefined : this.statusFilter();
    const sortBy = this.sortActive() && this.sortDirection() ? this.sortActive() : undefined;
    const sortDir = this.sortDirection() || undefined;
    this.loading.set(true);
    this.loadError.set(false);
    const cameraId = this.cameraFilterId() ?? undefined;
    this.pipelineService.listPaged({
      skip: this.pageIndex() * this.pageSize(),
      limit: this.pageSize(),
      q,
      status,
      camera_id: cameraId,
      sort_by: sortBy,
      sort_dir: sortDir,
    }).subscribe({
      next: (data) => {
        this.pipelines.set(data.items);
        if (this.selectAllMatching()) {
          this.selectedIds.set(new Set(data.items.map((p) => p.id)));
        } else {
          this.selectedIds.update((set) => {
            const ids = new Set(data.items.map((p) => p.id));
            const next = new Set<string>();
            for (const id of set) {
              if (ids.has(id)) next.add(id);
            }
            return next;
          });
        }
        this.totalPipelines.set(data.total);
        if (data.total === 0) {
          this.selectAllMatching.set(false);
        }
        if (data.summary) {
          this.statusSummary.set(data.summary);
        }
        if (cameraId && data.items.length) {
          this.cameraFilterName.set(data.items[0].camera_name ?? this.cameraFilterName());
        } else if (!cameraId) {
          this.cameraFilterName.set(null);
          this.cameraFilterDetail.set(null);
        }
        this._openFromQueryParamsIfNeeded(data.items);
        this.refreshHealthForRunning(data.items);
        this.loading.set(false);
      },
      error: (err) => {
        this.loading.set(false);
        this.loadError.set(true);
        this.toastr.error(
          err.error?.detail || this.translate.instant('TOAST.PIPELINE_LOAD_FAIL'),
          this.translate.instant('TOAST.ERROR'),
        );
      },
    });
  }

  workerHealthy(row: PipelineResponse): boolean | undefined {
    if (row.status !== 'running') return undefined;
    return this.healthById()[row.id];
  }

  onPageChange(ev: PageEvent): void {
    this.pageIndex.set(ev.pageIndex);
    this.pageSize.set(ev.pageSize);
    this.loadPipelines();
  }

  clearAllFilters(): void {
    this.searchQuery.set('');
    this.statusFilter.set('all');
    this.locationFilterId.set(null);
    this.roiFilter.set('all');
    this.scheduleFilter.set('all');
    this.selectAllMatching.set(false);
    this.pageIndex.set(0);
    this.loadPipelines();
  }

  /** @deprecated alias — use clearAllFilters */
  clearSearchAndStatus(): void {
    this.clearAllFilters();
  }

  applySavedViewFilters(f: Record<string, unknown>): void {
    this.searchQuery.set(typeof f['searchQuery'] === 'string' ? f['searchQuery'] : '');
    const status = f['statusFilter'];
    if (status === 'all' || status === 'running' || status === 'stopped' || status === 'error') {
      this.statusFilter.set(status);
    }
    const camRaw = f['cameraFilterId'];
    const camId = typeof camRaw === 'string' && camRaw.trim() ? camRaw.trim() : null;
    this.cameraFilterId.set(camId);
    if (camId) {
      this.loadCameraFilterDetail(camId);
    } else {
      this.cameraFilterDetail.set(null);
      this.cameraFilterName.set(null);
      this.cameraFilterPing.set(null);
    }
    const locRaw = f['locationFilterId'];
    this.locationFilterId.set(
      typeof locRaw === 'string' && locRaw.trim() ? locRaw.trim() : null,
    );
    const roi = f['roiFilter'];
    if (roi === 'all' || roi === 'yes' || roi === 'no') {
      this.roiFilter.set(roi);
    }
    const sched = f['scheduleFilter'];
    if (sched === 'all' || sched === 'yes' || sched === 'no') {
      this.scheduleFilter.set(sched);
    }
    if (typeof f['sortActive'] === 'string') {
      this.sortActive.set(f['sortActive']);
    }
    const dir = f['sortDirection'];
    if (dir === 'asc' || dir === 'desc' || dir === '') {
      this.sortDirection.set(dir);
    }
    const vm = f['viewMode'];
    if (vm === 'table' || vm === 'grid') {
      this.viewMode.set(vm);
      localStorage.setItem('pipeline_view_mode', vm);
    }
    this.selectAllMatching.set(false);
    this.pageIndex.set(0);
    this.loadPipelines();
  }

  copyStreamUrl(url: string | null | undefined, ev: Event): void {
    ev.stopPropagation();
    if (!url?.trim()) return;
    void navigator.clipboard.writeText(url.trim()).then(() => {
      this.toastr.success(
        this.translate.instant('CAMERAS.STREAM_URL_COPIED'),
        this.translate.instant('PIPELINES.TITLE'),
      );
    });
  }

  filterByCamera(row: PipelineResponse, ev: Event): void {
    ev.stopPropagation();
    void this.router.navigate(['/app/pipelines'], {
      queryParams: { camera_id: row.camera_id },
    });
  }

  openRoiDialog(row: PipelineResponse, ev?: Event): void {
    ev?.stopPropagation();
    this.openDialog(row, { focusRoi: true });
  }

  private refreshHealthForRunning(rows: PipelineResponse[]): void {
    const running = rows.filter((p) => p.status === 'running');
    if (!running.length) {
      this.healthById.set({});
      return;
    }
    const companyId = this.tokenService.getCompanyId() ?? undefined;
    this.pipelineService.getHealthBatch(
      running.map((p) => p.id),
      companyId,
    ).subscribe((list) => {
      const m: Record<string, boolean> = {};
      for (const h of list) {
        m[String(h.pipeline_id)] = h.healthy;
      }
      this.healthById.set(m);
    });
  }

  clearCameraFilter(): void {
    this.selectAllMatching.set(false);
    this.cameraFilterId.set(null);
    this.cameraFilterName.set(null);
    this.cameraFilterDetail.set(null);
    this.cameraFilterPing.set(null);
    this.pageIndex.set(0);
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { camera_id: null, openRoi: null, newPipelineCamera: null },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
    this.loadPipelines();
  }

  addPipelineForCamera(): void {
    const camId = this.cameraFilterId();
    if (!camId) return;
    this.openDialog(undefined, { defaultCameraId: camId });
  }

  private _openFromQueryParamsIfNeeded(data: PipelineResponse[]): void {
    const q = this.route.snapshot.queryParamMap;
    const camId = q.get('camera_id')?.trim();
    const openRoi = q.get('openRoi') === '1' || q.get('openRoi') === 'true';
    const newCam = q.get('newPipelineCamera')?.trim();
    const prefillAlgorithm = q.get('prefill_algorithm')?.trim();
    if (!openRoi && !newCam && !prefillAlgorithm) return;

    const clearActionQs = () =>
      this.router.navigate([], {
        relativeTo: this.route,
        queryParams: {
          openRoi: null,
          newPipelineCamera: null,
          prefill_algorithm: null,
        },
        queryParamsHandling: 'merge',
        replaceUrl: true,
      });

    if (prefillAlgorithm && !newCam) {
      clearActionQs();
      this.openDialog(undefined, { prefillAlgorithmCode: prefillAlgorithm });
      return;
    }

    if (openRoi && camId) {
      const pl = data.find((p) => p.camera_id === camId);
      clearActionQs();
      if (pl) {
        this.openDialog(pl, { focusRoi: true });
      } else {
        this.toastr.warning(
          this.translate.instant('PIPELINES.NO_PIPELINE_FOR_CAMERA'),
          this.translate.instant('PIPELINES.TITLE'),
        );
        this.openDialog(undefined, { defaultCameraId: camId });
      }
      return;
    }

    if (newCam) {
      clearActionQs();
      this.openDialog(undefined, { defaultCameraId: newCam });
    }
  }

  onPipelineRowClick(row: PipelineResponse): void {
    if (!this.isRowLiveReady(row)) return;
    void this.router.navigate(['/app', 'live', row.id], { queryParamsHandling: 'merge' });
  }

  async openDialog(
    pipeline?: PipelineResponse,
    opts?: { focusRoi?: boolean; defaultCameraId?: string | null; prefillAlgorithmCode?: string | null },
  ): Promise<void> {
    let data: PipelineDialogData = pipeline ?? null;
    if (pipeline && opts?.focusRoi) {
      data = { pipeline, focusRoi: true };
    } else if (!pipeline && (opts?.defaultCameraId || opts?.prefillAlgorithmCode)) {
      data = {
        pipeline: null,
        defaultCameraId: opts.defaultCameraId ?? null,
        prefillAlgorithmCode: opts.prefillAlgorithmCode ?? null,
      };
    }
    // Lazy-load the dialog bundle on first open (kept out of the page chunk).
    const { PipelineDialogComponent } = await import('./pipeline-dialog.component');
    this.dialog
      .open(PipelineDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data })
      .afterClosed()
      .subscribe((result) => {
        if (result) this.loadPipelines();
      });
  }

  startPipeline(id: string): void {
    this.beginStart(id);
  }

  restartPipeline(row: PipelineResponse, ev?: Event): void {
    ev?.stopPropagation();
    if (this.isRowBusy(row.id)) return;
    if (row.status === 'running') {
      this.clearStartPoll(row.id);
      this.setTransition(row.id, 'stopping');
      const companyId = this.tokenService.getCompanyId() ?? undefined;
      this.pipelineService.stop(row.id, companyId).subscribe({
        next: () => {
          this.setTransition(row.id, null);
          this.beginStart(row.id);
        },
        error: (err) => {
          this.setTransition(row.id, null);
          this.loadPipelines();
          this.toastr.error(
            err.error?.detail || this.translate.instant('TOAST.PIPELINE_STOP_FAIL'),
            this.translate.instant('TOAST.ERROR'),
          );
        },
      });
      return;
    }
    this.beginStart(row.id);
  }

  stopPipeline(id: string): void {
    if (this.isRowBusy(id)) return;
    this.clearStartPoll(id);
    this.setTransition(id, 'stopping');
    const companyId = this.tokenService.getCompanyId() ?? undefined;
    this.pipelineService.stop(id, companyId).subscribe({
      next: () => {
        this.setTransition(id, null);
        this.toastr.success(
          this.translate.instant('TOAST.PIPELINE_STOPPED'),
          this.translate.instant('TOAST.SUCCESS'),
        );
        this.loadPipelines();
      },
      error: (err) => {
        this.setTransition(id, null);
        this.loadPipelines();
        this.toastr.error(
          err.error?.detail || this.translate.instant('TOAST.PIPELINE_STOP_FAIL'),
          this.translate.instant('TOAST.ERROR'),
        );
      },
    });
  }

  deletePipeline(pipeline: PipelineResponse): void {
    const isRunning = pipeline.status === 'running';
    const data: ConfirmDialogData = {
      title: this.translate.instant('CONFIRM_DIALOG.DELETE_PIPELINE_TITLE'),
      message: isRunning
        ? this.translate.instant('CONFIRM_DIALOG.DELETE_PIPELINE_RUNNING')
        : this.translate.instant('CONFIRM_DIALOG.DELETE_PIPELINE_STOPPED'),
      confirmText: this.translate.instant('CONFIRM_DIALOG.BTN_DELETE'),
      cancelText: this.translate.instant('CONFIRM_DIALOG.BTN_CANCEL'),
      color: 'warn',
      icon: 'delete_forever',
    };
    this.dialog
      .open(ConfirmDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data })
      .afterClosed()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((confirmed) => {
        if (!confirmed) return;
        this.pipelineService.delete(pipeline.id).subscribe({
          next: () => {
            this.toastr.success(
              this.translate.instant('TOAST.PIPELINE_DELETED'),
              this.translate.instant('TOAST.SUCCESS'),
            );
            this.loadPipelines();
          },
          error: (err) =>
            this.toastr.error(
              err.error?.detail || this.translate.instant('TOAST.PIPELINE_DELETE_FAIL'),
              this.translate.instant('TOAST.ERROR'),
            ),
        });
      });
  }
}
