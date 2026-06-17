import {
  afterNextRender,
  Component,
  computed,
  DestroyRef,
  effect,
  ElementRef,
  inject,
  Injector,
  OnInit,
  PLATFORM_ID,
  signal,
  viewChild,
} from '@angular/core';
import { DecimalPipe, isPlatformBrowser } from '@angular/common';
import { RouterLink } from '@angular/router';
import { MatDialog } from '@angular/material/dialog';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatTooltipModule } from '@angular/material/tooltip';
import { NgxEchartsDirective } from 'ngx-echarts';
import type { EChartsOption } from 'echarts';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { forkJoin, finalize, interval } from 'rxjs';
import { CameraService } from '../../core/services/camera.service';
import { PipelineService } from '../../core/services/pipeline.service';
import { CameraResponse, EventResponse, PipelineResponse } from '../../core/models';
import { EventService } from '../../core/services/event.service';
import { UserService } from '../../core/services/user.service';
import { TokenService } from '../../core/services/token.service';
import { DashboardService } from '../../core/services/dashboard.service';
import { DetectionAlertService } from '../../core/services/detection-alert.service';
import { WebSocketService } from '../../core/services/websocket.service';
import { SkeletonLoaderComponent } from '../../shared/components/skeleton-loader/skeleton-loader.component';
import { StatisticsCardComponent } from '../../shared/components/statistics-card/statistics-card.component';
import { KpiGridComponent } from '../../shared/components/kpi-grid/kpi-grid.component';
import { resolveApiMediaUrl } from '../../core/utils/api-media-url';
import { APP_M3_DIALOG_DEFAULTS } from '../../core/dialog/app-dialog-defaults';
import { EventDetailDialogComponent } from '../events/event-detail-dialog.component';
import { eventResponseFromWsRecord } from '../events/event-detail-from-live';
import { WelcomeWizardComponent } from '../../shared/components/welcome-wizard/welcome-wizard.component';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ChartThemeService } from '../../core/services/chart-theme.service';
import { ThemeService } from '../../core/services/theme.service';
import { ToastrService } from 'ngx-toastr';
import { translateEventStatus, translateEventType } from '../../core/utils/event-type-label';
import {
  buildDetectionLabelBarOptions,
  buildDowHourHeatmapOptions,
  buildEventTypeDonutOptions,
  buildHourlyChartOptions,
  buildStackedEventBarChartOptions,
  buildTopPipelinesChartOptions,
  topPipelineBarLabel as formatTopPipelineBarLabel,
  topPipelineTooltip as formatTopPipelineTooltip,
} from '../../core/utils/dashboard-chart-builders';
import { IvapChartPanelComponent } from '../../shared/components/ivap-chart-panel/ivap-chart-panel.component';
import { IvapChartScopeFilterPanelComponent } from '../../shared/components/ivap-chart-scope-filter-panel/ivap-chart-scope-filter-panel.component';
import { DASHBOARD_DATE_RANGE_PROFILE } from '../../core/config/date-range-filter.config';
import {
  buildDashboardFilterDates,
  DateRangePreset,
  inclusiveEndDate,
  resolvePresetBounds,
} from '../../core/utils/date-range';
import { DateRangeFilterChange } from '../../shared/components/date-range-filter/date-range-filter.component';
import type {
  DetectionLabelCount,
  EventsByDayAndType,
  EventsByDowHour,
  HourlyDistribution,
  TopPipeline,
} from '../../core/services/dashboard.service';
import {
  eventCameraLabel,
  eventConfidenceColor,
  eventConfidencePercent,
  eventDetectionCount,
  eventListPrimaryLabel,
  eventPipelineLabel,
  eventRelativeTime,
} from '../../core/utils/event-display';
import { hasUnknownFaceDetection } from '../../core/utils/face-matches-summary';
import { AppBadgeComponent, BadgeStatus } from '../../shared/components/app-badge/app-badge.component';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state.component';
import { SetupChecklistComponent } from '../../shared/components/setup-checklist/setup-checklist.component';

const DASH_DETECTION_ALERTS_KEY = 'ivap_dashboard_detection_alerts';
const DASH_CHART_FILTERS_KEY = 'ivap_dashboard_chart_filters';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    DecimalPipe,
    RouterLink,
    MatCardModule,
    MatIconModule,
    MatButtonModule,
    MatTooltipModule,
    NgxEchartsDirective,
    SkeletonLoaderComponent,
    StatisticsCardComponent,
    KpiGridComponent,
    AppBadgeComponent,
    TranslateModule,
    SetupChecklistComponent,
    EmptyStateComponent,
    IvapChartPanelComponent,
    IvapChartScopeFilterPanelComponent,
  ],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.scss',
})
export class DashboardComponent implements OnInit {
  private cameraService = inject(CameraService);
  private pipelineService = inject(PipelineService);
  private eventService = inject(EventService);
  private userService = inject(UserService);
  private dashboardService = inject(DashboardService);
  private tokenService = inject(TokenService);
  private wsService = inject(WebSocketService);
  private destroyRef = inject(DestroyRef);
  private dialog = inject(MatDialog);
  private chartTheme = inject(ChartThemeService);
  private themeService = inject(ThemeService);
  private translate = inject(TranslateService);
  private toastr = inject(ToastrService);
  private detectionAlert = inject(DetectionAlertService);
  private readonly injector = inject(Injector);
  private readonly platformId = inject(PLATFORM_ID);

  /** Left charts column — observed so the events panel matches its height on xl+. */
  chartsColumnRef = viewChild<ElementRef<HTMLElement>>('chartsColumn');
  chartsColumnHeight = signal<number | null>(null);
  private chartsColumnHeightObserver: ResizeObserver | null = null;

  /** Toasts + sound on new detection events (persisted). */
  detectionAlertsEnabled = signal(true);

  /** true เมื่อได้รับ event ผ่าน WebSocket */
  wsLive = signal(false);

  /** เหตุการณ์ใหม่จาก WS ที่ยังไม่ได้ merge กับ aggregates / กราฟจาก API */
  pendingNewCount = signal(0);

  private static readonly ALARM_WALL_LIMIT = 12;

  loading = signal(true);
  refreshing = signal(false);
  lastRefreshedAt = signal<Date | null>(null);
  
  /** Date range for chart aggregates (preset bar — shared with Analytics). */
  datePreset = signal<DateRangePreset>('7');
  dateStart = signal<Date | null>(null);
  dateEnd = signal<Date | null>(null);
  readonly dashboardDateProfile = DASHBOARD_DATE_RANGE_PROFILE;

  /** Optional scope filters (API supports camera_id / pipeline_id). */
  filterCameraId = signal('');
  filterPipelineId = signal('');
  pipelines = signal<PipelineResponse[]>([]);

  /** Chart filter panel visible (persisted; default hidden). */
  chartFiltersExpanded = signal(false);

  /** False after any failed load/refresh (toast + banner); true after successful fetch. */
  loadOk = signal(true);

  cameraCount = signal(0);
  cameras = signal<CameraResponse[]>([]);
  /** จำนวนกล้องทั้งหมดในระบบ (ใช้เปรียบกับ active_cameras เพื่อ progress bar) */
  totalCameras = signal(0);
  latestAlarms = signal<EventResponse[]>([]);
  hoverPreview = signal<{ url: string; x: number; y: number } | null>(null);
  activePipelines = signal(0);
  eventsToday = signal(0);
  pendingEvents = signal(0);
  userCount = signal(0);
  faceEvents24h = signal(0);

  eventChartOptions = signal<EChartsOption>({});
  eventTypeChartOptions = signal<EChartsOption>({});
  dowHourHeatmapOptions = signal<EChartsOption>({});
  topPipelinesChartOptions = signal<EChartsOption>({});
  hourlyChartOptions = signal<EChartsOption>({});
  detectionLabelChartOptions = signal<EChartsOption>({});

  /** Top pipelines from aggregates (display list). */
  topPipelines = signal<TopPipeline[]>([]);

  /** Detection label counts (all models — from payload.detections[]). */
  detectionsByLabel = signal<DetectionLabelCount[]>([]);

  /** timezone ที่ API ใช้สำหรับ heatmap dow×hour */
  heatmapTz = signal('UTC');

  /** Last aggregate slices used for charts — rebuilt on language change without refetching. */
  private chartSourceEventsByDay = signal<{ date: string; count: number }[] | undefined>(undefined);
  private chartSourceEventsByType = signal<{ event_type: string; count: number }[] | undefined>(undefined);
  private chartSourceEventsByDayAndType = signal<EventsByDayAndType[] | undefined>(undefined);
  private chartSourceEventsByDowHour = signal<EventsByDowHour[] | undefined>(undefined);
  private chartSourceHourly = signal<HourlyDistribution[] | undefined>(undefined);
  private chartSourceDetectionsByLabel = signal<DetectionLabelCount[] | undefined>(undefined);

  onlineCamerasCount = computed(() => this.cameras().filter((c) => c.is_active).length);

  filteredPipelines = computed(() => {
    const camId = this.filterCameraId();
    const list = this.pipelines();
    if (!camId) return list;
    return list.filter((p) => p.camera_id === camId);
  });

  hasActiveFilters = computed(() => !!(this.filterCameraId() || this.filterPipelineId()));

  cameraProgressPct = computed(() => {
    const total = this.totalCameras();
    // active_cameras (กล้องที่ is_active=true ใน DB) / จำนวนกล้องทั้งหมด
    return total > 0 ? Math.min(100, Math.round((this.cameraCount() / total) * 100)) : 0;
  });

  pipelineProgressPct = computed(() => {
    const total = this.cameras().length;
    return total > 0 ? Math.min(100, Math.round((this.activePipelines() / total) * 100)) : 0;
  });

  pendingProgressPct = computed(() => {
    const total = this.eventsToday();
    return total > 0 ? Math.round((this.pendingEvents() / total) * 100) : 0;
  });

  faceProgressPct = computed(() => Math.min(100, Math.round((this.faceEvents24h() / 200) * 100)));

  private readonly themeChartRefresh = effect(() => {
    this.themeService.theme();
    this.rebuildChartsFromCachedSources();
  });

  private readonly syncChartsColumnHeight = effect(() => {
    if (this.loading()) {
      this.chartsColumnHeight.set(null);
      this.disconnectChartsColumnHeightObserver();
      return;
    }
    afterNextRender(() => this.connectChartsColumnHeightObserver(), { injector: this.injector });
  });

  ngOnInit(): void {
    try {
      const raw = localStorage.getItem(DASH_DETECTION_ALERTS_KEY);
      if (raw === '0') {
        this.detectionAlertsEnabled.set(false);
        this.detectionAlert.setMuted(true);
      }
      const filtersRaw = localStorage.getItem(DASH_CHART_FILTERS_KEY);
      if (filtersRaw === '1') {
        this.chartFiltersExpanded.set(true);
      }
    } catch {
      /* ignore */
    }

    this.checkWelcomeWizard();

    const initial = resolvePresetBounds('7');
    if (initial) {
      this.dateStart.set(initial.start);
      this.dateEnd.set(inclusiveEndDate(initial));
    }

    this.pipelineService.list().pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (rows) => this.pipelines.set(rows),
      error: () => this.pipelines.set([]),
    });

    this.destroyRef.onDestroy(() => this.disconnectChartsColumnHeightObserver());

    this.loadData(true);
    interval(60_000)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.loadData(false));

    this.translate.onLangChange.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(() => {
      this.rebuildChartsFromCachedSources();
    });

    this.wsService.wsReconnected$.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(() => {
      if (this.loadOk() && !this.refreshing()) {
        this.loadData(false);
      }
    });

    this._subscribeRealtimeEvents();
  }

  /**
   * Subscribe WebSocket events stream — รับ PIPELINE_STARTED/STOPPED + detection events
   * เพื่ออัปเดต activePipelines counter และ pending events แบบ real-time
   */
  private _subscribeRealtimeEvents(): void {
    this.wsService
      .connectEvents()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (event) => {
          this.wsLive.set(true);
          const eventType = event['event_type'] as string | undefined;
          if (!eventType) return;

          // Pipeline lifecycle counters
          if (eventType === 'PIPELINE_STARTED') {
            this.activePipelines.update((n) => n + 1);
          } else if (eventType === 'PIPELINE_STOPPED' || eventType === 'PIPELINE_ERROR') {
            this.activePipelines.update((n) => Math.max(0, n - 1));
          } else if (!eventType.startsWith('PIPELINE_')) {
            this.eventsToday.update((n) => n + 1);
            this.pendingEvents.update((n) => n + 1);
            this._prependLiveAlarm(event);
            this._notifyLiveDetection(event);
          }
        },
        error: () => this.wsLive.set(false),
      });
  }

  private _prependLiveAlarm(ev: Record<string, unknown>): void {
    const companyId = this.tokenService.getCompanyId() ?? '';
    const row = eventResponseFromWsRecord(ev, companyId, (cameraId) =>
      this.cameras().find((c) => c.id === cameraId)?.name,
    );
    if (!row) return;

    this.pendingNewCount.update((n) => n + 1);
    if (row.event_type === 'face_recognition') {
      this.faceEvents24h.update((n) => n + 1);
    }

    const key = row.id;
    this.latestAlarms.update((list) => {
      const withoutDup = list.filter((x) => x.id !== key);
      return [row, ...withoutDup].slice(0, DashboardComponent.ALARM_WALL_LIMIT);
    });
  }


  refresh(): void {
    this.loadData(false);
  }

  onDateRangeChange(change: DateRangeFilterChange): void {
    this.datePreset.set(change.preset);
    this.dateStart.set(change.startDate);
    this.dateEnd.set(change.endDate);
    this.loadData(true);
  }

  onCameraFilterChange(cameraId: string): void {
    this.filterCameraId.set(cameraId);
    const pid = this.filterPipelineId();
    if (pid && cameraId) {
      const ok = this.pipelines().some((p) => p.id === pid && p.camera_id === cameraId);
      if (!ok) this.filterPipelineId.set('');
    }
    this.loadData(true);
  }

  onPipelineFilterChange(pipelineId: string): void {
    this.filterPipelineId.set(pipelineId);
    this.loadData(true);
  }

  clearDashboardFilters(): void {
    if (!this.hasActiveFilters()) return;
    this.filterCameraId.set('');
    this.filterPipelineId.set('');
    this.loadData(true);
  }

  /** Bar chart label: camera on line 1, pipeline/model on line 2. */
  topPipelineBarLabel(row: TopPipeline): string {
    return formatTopPipelineBarLabel(row, this.translate);
  }

  topPipelineTooltip(row: TopPipeline): string {
    return formatTopPipelineTooltip(row, this.translate);
  }

  private checkWelcomeWizard(): void {
    try {
      if (!localStorage.getItem('ivap_welcome_seen')) {
        this.dialog.open(WelcomeWizardComponent, {
          ...APP_M3_DIALOG_DEFAULTS,
          width: 'min(600px, 94vw)',
          disableClose: true,
        }).afterClosed().subscribe(() => {
          localStorage.setItem('ivap_welcome_seen', '1');
        });
      }
    } catch {
      /* ignore */
    }
  }

  toggleChartFilters(): void {
    this.onChartFiltersExpandedChange(!this.chartFiltersExpanded());
  }

  onChartFiltersExpandedChange(expanded: boolean): void {
    this.chartFiltersExpanded.set(expanded);
    try {
      localStorage.setItem(DASH_CHART_FILTERS_KEY, expanded ? '1' : '0');
    } catch {
      /* ignore */
    }
  }

  toggleDetectionAlerts(): void {
    const next = !this.detectionAlertsEnabled();
    this.detectionAlertsEnabled.set(next);
    this.detectionAlert.setMuted(!next);
    try {
      localStorage.setItem(DASH_DETECTION_ALERTS_KEY, next ? '1' : '0');
    } catch {
      /* ignore */
    }
  }

  private buildChartDateFilters(): {
    days?: number;
    type_days?: number;
    start_date?: string;
    end_date?: string;
  } {
    const built = buildDashboardFilterDates(
      this.datePreset(),
      this.dateStart(),
      this.dateEnd(),
    );
    if (built.days !== undefined) {
      return { days: built.days, type_days: built.days };
    }
    return built;
  }

  private loadData(isInitial: boolean): void {
    if (isInitial) {
      this.loading.set(true);
    } else {
      this.refreshing.set(true);
    }

    const companyId = this.tokenService.getCompanyId() ?? undefined;
    const since24h = new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString();
    const heatmapTimezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    const cameraId = this.filterCameraId() || undefined;
    const pipelineId = this.filterPipelineId() || undefined;

    forkJoin({
      aggregates: this.dashboardService.getAggregates(companyId, {
        ...this.buildChartDateFilters(),
        heatmap_timezone: heatmapTimezone,
        camera_id: cameraId,
        pipeline_id: pipelineId,
      }),
      cameras: this.cameraService.list(companyId),
      alarms: this.eventService.list({ skip: 0, limit: 12 }),
      users: this.userService.list({ company_id: companyId, skip: 0, limit: 1 }),
      face24h: this.eventService.listFaces({ skip: 0, limit: 1, start_date: since24h }),
    })
      .pipe(
        finalize(() => {
          this.loading.set(false);
          this.refreshing.set(false);
        }),
      )
      .subscribe({
        next: (res) => {
          const { summary } = res.aggregates;
          this.cameraCount.set(summary.active_cameras);
          this.activePipelines.set(summary.running_pipelines);
          this.eventsToday.set(summary.total_events);
          this.pendingEvents.set(summary.pending_events);
          this.userCount.set(res.users.total);
          this.faceEvents24h.set(res.face24h.total);
          this.cameras.set(res.cameras);
          // ใช้จำนวนกล้องจาก API list เป็น total สำหรับ progress bar
          this.totalCameras.set(res.cameras.length);
          this.latestAlarms.set(res.alarms.items);
          this.lastRefreshedAt.set(new Date());
          this.loadOk.set(true);
          this.pendingNewCount.set(0);

          this.chartSourceEventsByDay.set(res.aggregates.events_by_day);
          this.chartSourceEventsByType.set(res.aggregates.events_by_type);
          this.chartSourceEventsByDayAndType.set(res.aggregates.events_by_day_and_type ?? []);
          this.chartSourceEventsByDowHour.set(res.aggregates.events_by_dow_hour ?? []);
          this.chartSourceHourly.set(res.aggregates.hourly_distribution ?? []);
          this.chartSourceDetectionsByLabel.set(res.aggregates.detections_by_label ?? []);
          this.detectionsByLabel.set(res.aggregates.detections_by_label ?? []);
          this.topPipelines.set(res.aggregates.top_pipelines ?? []);
          this.heatmapTz.set(res.aggregates.events_heatmap_timezone ?? heatmapTimezone);
          this.rebuildChartsFromCachedSources();
        },
        error: (err) => {
          this.loadOk.set(false);
          this.toastr.error(
            err.error?.detail || this.translate.instant('DASHBOARD.TOAST_LOAD_ERR'),
            this.translate.instant('DASHBOARD.TOAST_LOAD_ERR_TITLE'),
          );
        },
      });
  }

  snapshotUrl(url: string | null | undefined): string | null {
    return resolveApiMediaUrl(url);
  }

  alarmListImageUrl(alarm: EventResponse): string | null {
    return this.snapshotUrl(alarm.snapshot_thumbnail_url ?? alarm.snapshot_url);
  }

  alarmPreviewImageUrl(alarm: EventResponse): string | null {
    return this.snapshotUrl(alarm.snapshot_url ?? alarm.snapshot_thumbnail_url);
  }

  showAlarmPreview(ev: MouseEvent, alarm: EventResponse): void {
    const url = this.alarmPreviewImageUrl(alarm);
    if (!url) return;
    const rect = (ev.currentTarget as HTMLElement).getBoundingClientRect();
    this.hoverPreview.set({
      url,
      x: rect.left - 8,
      y: rect.top + rect.height / 2,
    });
  }

  hideAlarmPreview(): void {
    this.hoverPreview.set(null);
  }

  alarmPrimaryLabel(alarm: EventResponse): string {
    return eventListPrimaryLabel(alarm);
  }

  alarmPipelineLabel(alarm: EventResponse): string {
    return eventPipelineLabel(alarm);
  }

  alarmCameraLabel(alarm: EventResponse): string | null {
    return eventCameraLabel(alarm);
  }

  alarmDetectionCount(alarm: EventResponse): number {
    return eventDetectionCount(alarm);
  }

  alarmConfidencePercent(alarm: EventResponse): number | null {
    return eventConfidencePercent(alarm.confidence);
  }

  alarmConfidenceColor(alarm: EventResponse): string {
    return eventConfidenceColor(alarm.confidence);
  }

  alarmRelativeTime(alarm: EventResponse): string {
    return eventRelativeTime(this.translate, alarm.created_at);
  }

  alarmEventTypeLabel(alarm: EventResponse): string {
    return translateEventType(this.translate, alarm.event_type);
  }

  alarmHasClip(alarm: EventResponse): boolean {
    return !!alarm.clip_url?.trim();
  }

  alarmShowUnknownFace(alarm: EventResponse): boolean {
    return alarm.event_type === 'face_recognition' && hasUnknownFaceDetection(alarm.payload);
  }

  alarmStatusBadge(status: string): BadgeStatus {
    switch (status) {
      case 'pending':
        return 'warning';
      case 'handled':
        return 'success';
      case 'dismissed':
        return 'offline';
      default:
        return 'info';
    }
  }

  openEventDetail(alarm: EventResponse): void {
    this.dialog.open(EventDetailDialogComponent, {
      ...APP_M3_DIALOG_DEFAULTS,
      data: alarm,
    });
  }

  onAlarmCardKeydown(ev: KeyboardEvent, alarm: EventResponse): void {
    if (ev.key === 'Enter' || ev.key === ' ') {
      ev.preventDefault();
      this.openEventDetail(alarm);
    }
  }

  /** Localized event row status for alarm wall badges. */
  eventStatusLabel(status: string | null | undefined): string {
    return translateEventStatus(this.translate, status);
  }

  /** Re-applies chart options using current `TranslateService` language (labels, axes, pie names). */
  private rebuildChartsFromCachedSources(): void {
    const byDay = this.chartSourceEventsByDay();
    const byType = this.chartSourceEventsByType();
    const byDayAndType = this.chartSourceEventsByDayAndType();
    if (byDay !== undefined && byType !== undefined) {
      this.buildStackedEventChart(byDay, byType, byDayAndType ?? []);
    }
    if (byType !== undefined) {
      this.buildEventTypeChart(byType);
    }
    const dowHour = this.chartSourceEventsByDowHour();
    if (dowHour !== undefined) {
      this.buildDowHourHeatmap(dowHour);
    }
    const topPipelines = this.topPipelines();
    this.buildTopPipelinesChart(topPipelines);
    const hourly = this.chartSourceHourly();
    if (hourly !== undefined) {
      this.buildHourlyChart(hourly);
    }
    const byLabel = this.chartSourceDetectionsByLabel();
    if (byLabel !== undefined) {
      this.buildDetectionLabelChart(byLabel);
    }
  }

  /** Stacked bar — daily counts split by event type (uses API day×type when available). */
  private buildStackedEventChart(
    dailyData: { date: string; count: number }[],
    typeData: { event_type: string; count: number }[],
    dayAndTypeData: EventsByDayAndType[],
  ): void {
    this.eventChartOptions.set(
      buildStackedEventBarChartOptions(
        dailyData,
        typeData,
        dayAndTypeData,
        this.chartTheme,
        this.translate,
      ),
    );
  }

  private buildEventTypeChart(data: { event_type: string; count: number }[]): void {
    this.eventTypeChartOptions.set(
      buildEventTypeDonutOptions(data, this.chartTheme, this.translate),
    );
  }

  private _notifyLiveDetection(ev: Record<string, unknown>): void {
    if (!this.detectionAlertsEnabled()) return;
    const status = ev['status'] as string | undefined;
    if (status && status !== 'pending') return;

    this.detectionAlert.showDetectionToast(ev, {
      playSound: false,
      announce: true,
      blinkTitle: false,
    });
  }

  /** Horizontal bar — detection class labels from all event payloads. */
  private buildDetectionLabelChart(data: DetectionLabelCount[]): void {
    this.detectionLabelChartOptions.set(
      buildDetectionLabelBarOptions(data, this.chartTheme, this.translate),
    );
  }

  private buildDowHourHeatmap(rows: EventsByDowHour[]): void {
    this.dowHourHeatmapOptions.set(
      buildDowHourHeatmapOptions(rows, this.chartTheme, this.translate),
    );
  }

  private buildTopPipelinesChart(data: TopPipeline[]): void {
    this.topPipelinesChartOptions.set(
      buildTopPipelinesChartOptions(data, this.chartTheme, this.translate),
    );
  }

  private buildHourlyChart(data: HourlyDistribution[]): void {
    this.hourlyChartOptions.set(
      buildHourlyChartOptions(data, this.chartTheme, this.translate),
    );
  }

  private connectChartsColumnHeightObserver(): void {
    if (!isPlatformBrowser(this.platformId)) return;
    const el = this.chartsColumnRef()?.nativeElement;
    if (!el) return;

    this.disconnectChartsColumnHeightObserver();
    this.chartsColumnHeightObserver = new ResizeObserver(([entry]) => {
      const h = Math.round(entry.contentRect.height);
      if (h > 0) this.chartsColumnHeight.set(h);
    });
    this.chartsColumnHeightObserver.observe(el);
  }

  private disconnectChartsColumnHeightObserver(): void {
    this.chartsColumnHeightObserver?.disconnect();
    this.chartsColumnHeightObserver = null;
  }
}
