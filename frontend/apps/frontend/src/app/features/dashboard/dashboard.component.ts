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
import { DatePipe, DecimalPipe, isPlatformBrowser } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { MatDialog } from '@angular/material/dialog';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatSelectModule } from '@angular/material/select';
import { MatFormFieldModule } from '@angular/material/form-field';
import { IvapFormFieldDirective } from '../../shared/components/ivap-form-field/ivap-form-field.directive';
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
import type {
  DetectionLabelCount,
  EventsByDayAndType,
  EventsByDowHour,
  HourlyDistribution,
  TopCamera,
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
  translateDetectionLabel,
} from '../../core/utils/event-display';
import { hasUnknownFaceDetection } from '../../core/utils/face-matches-summary';
import { AppBadgeComponent, BadgeStatus } from '../../shared/components/app-badge/app-badge.component';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state.component';
import { SetupChecklistComponent } from '../../shared/components/setup-checklist/setup-checklist.component';
import {
  IVAP_FIELD_WIDTH_FILTER_MD,
  IVAP_FIELD_WIDTH_FILTER_SM,
  IVAP_FIELD_WIDTH_FILTER_XS,
} from '../../shared/components/ivap-form-field/ivap-form-field.constants';

const DASH_DETECTION_ALERTS_KEY = 'ivap_dashboard_detection_alerts';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    DatePipe,
    DecimalPipe,
    RouterLink,
    MatCardModule,
    MatIconModule,
    MatButtonModule,
    MatTooltipModule,
    MatSelectModule,
    MatFormFieldModule,
    IvapFormFieldDirective,
    NgxEchartsDirective,
    SkeletonLoaderComponent,
    StatisticsCardComponent,
    KpiGridComponent,
    AppBadgeComponent,
    TranslateModule,
    FormsModule,
    SetupChecklistComponent,
    EmptyStateComponent,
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
  
  /** Currently selected dashboard range in days */
  dashboardDays = signal(7);

  /** Optional scope filters (API supports camera_id / pipeline_id). */
  filterCameraId = signal('');
  filterPipelineId = signal('');
  pipelines = signal<PipelineResponse[]>([]);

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
  topCamerasChartOptions = signal<EChartsOption>({});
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
  private chartSourceTopCameras = signal<TopCamera[] | undefined>(undefined);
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

  /** Inclusive local calendar end (today) for chart range label. */
  dashboardRangeEnd = computed(() => {
    const end = new Date();
    end.setHours(0, 0, 0, 0);
    return end;
  });

  /** Local calendar start for chart range label (matches API rolling `days`). */
  dashboardRangeStart = computed(() => {
    const start = new Date(this.dashboardRangeEnd());
    start.setDate(start.getDate() - this.dashboardDays());
    return start;
  });

  readonly fieldWidthSm = IVAP_FIELD_WIDTH_FILTER_SM;
  readonly fieldWidthMd = IVAP_FIELD_WIDTH_FILTER_MD;
  readonly fieldWidthXs = IVAP_FIELD_WIDTH_FILTER_XS;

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
    } catch {
      /* ignore */
    }

    this.checkWelcomeWizard();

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

  onDaysChange(days: number): void {
    this.dashboardDays.set(days);
    this.loadData(true); // show loader when date range changes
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

  pipelineFilterLabel(p: PipelineResponse): string {
    const cam = this.cameras().find((c) => c.id === p.camera_id)?.name ?? p.camera_id?.slice(0, 8);
    const model = p.model_name?.trim() || p.model_type?.trim() || 'AI';
    return `${cam} → ${model}`;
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

  private loadData(isInitial: boolean): void {
    if (isInitial) {
      this.loading.set(true);
    } else {
      this.refreshing.set(true);
    }

    const companyId = this.tokenService.getCompanyId() ?? undefined;
    const since24h = new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString();
    const currentDays = this.dashboardDays();

    const heatmapTimezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    const cameraId = this.filterCameraId() || undefined;
    const pipelineId = this.filterPipelineId() || undefined;

    forkJoin({
      aggregates: this.dashboardService.getAggregates(companyId, {
        days: currentDays,
        type_days: currentDays,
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
          this.chartSourceTopCameras.set(res.aggregates.top_cameras ?? []);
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
    const topCameras = this.chartSourceTopCameras();
    if (topCameras !== undefined) {
      this.buildTopCamerasChart(topCameras);
    }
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
    const t = this.chartTheme;
    const colors = [...t.palette];
    const yName = this.translate.instant('DASHBOARD.CHART_Y_EVENTS');

    if (!dailyData.length || !typeData.length) {
      this.eventChartOptions.set({});
      return;
    }

    const dates = dailyData.map((d) => d.date);
    const xLabels = dates.map((d) => d.slice(5));
    const eventTypes = typeData.map((et) => et.event_type);
    const useDayAndType = dayAndTypeData.length > 0;
    const dayTypeLookup = new Map<string, number>();
    if (useDayAndType) {
      for (const row of dayAndTypeData) {
        dayTypeLookup.set(`${row.date}|${row.event_type}`, row.count);
      }
    }
    const totalsByType = typeData.reduce((acc, d) => acc + d.count, 0) || 1;

    const series = eventTypes.map((et, i) => {
      let data: number[];
      if (useDayAndType) {
        data = dates.map((date) => dayTypeLookup.get(`${date}|${et}`) ?? 0);
      } else {
        const ratio = (typeData.find((x) => x.event_type === et)?.count ?? 0) / totalsByType;
        data = dailyData.map((d) => Math.round(d.count * ratio));
      }
      return {
        name: translateEventType(this.translate, et),
        type: 'bar' as const,
        stack: 'total',
        emphasis: { focus: 'series' as const },
        data,
        itemStyle: { color: colors[i % colors.length], borderRadius: i === eventTypes.length - 1 ? [4, 4, 0, 0] : 0 },
        barMaxWidth: 28,
      };
    });

    this.eventChartOptions.set({
      tooltip: { ...t.tooltipAxis(), trigger: 'axis' },
      legend: {
        data: eventTypes.map((et) => translateEventType(this.translate, et)),
        textStyle: { color: t.axisLabel, fontSize: 10 },
        bottom: 0,
        type: 'scroll',
      },
      grid: { left: '8%', right: '5%', bottom: '20%', top: '12%' },
      xAxis: t.xAxisCategory(xLabels),
      yAxis: t.yAxisValue(yName),
      series,
    });
  }

  private buildEventTypeChart(data: { event_type: string; count: number }[]): void {
    const t = this.chartTheme;
    const colors = [...t.palette];
    const pieChrome = t.pieSeriesChrome();
    this.eventTypeChartOptions.set({
      tooltip: t.tooltipItem(),
      series: [
        {
          type: 'pie',
          radius: ['45%', '70%'],
          data: data.map((d, i) => ({
            value: d.count,
            name: translateEventType(this.translate, d.event_type),
            itemStyle: { color: colors[i % colors.length] },
          })),
          label: { show: true, formatter: '{b}: {c}', ...pieChrome.label },
          emphasis: pieChrome.emphasis,
        },
      ],
    });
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
    const t = this.chartTheme;
    const colors = [...t.palette];
    if (!data.length) {
      this.detectionLabelChartOptions.set({});
      return;
    }
    const sorted = [...data].sort((a, b) => a.count - b.count);
    const categories = sorted.map((d) => translateDetectionLabel(this.translate, d.label));
    const values = sorted.map((d) => d.count);
    this.detectionLabelChartOptions.set({
      tooltip: t.tooltipAxis(),
      grid: { left: '32%', right: '10%', bottom: '10%', top: '8%' },
      xAxis: {
        type: 'value',
        axisLabel: { color: t.axisLabel },
        axisLine: { lineStyle: { color: t.axisLine } },
        splitLine: { lineStyle: { color: 'rgba(148,163,184,0.1)' } },
      },
      yAxis: {
        type: 'category',
        data: categories,
        axisLabel: { color: t.axisLabel, fontSize: 11 },
        axisLine: { lineStyle: { color: t.axisLine } },
      },
      series: [
        {
          type: 'bar',
          data: values.map((v, i) => ({
            value: v,
            itemStyle: {
              color: {
                type: 'linear',
                x: 0,
                y: 0,
                x2: 1,
                y2: 0,
                colorStops: [
                  { offset: 0, color: colors[i % colors.length] + '33' },
                  { offset: 1, color: colors[i % colors.length] },
                ],
              },
              borderRadius: [0, 4, 4, 0],
            },
          })),
          barWidth: '60%',
          label: { show: true, position: 'right', color: t.axisLabel, fontSize: 11 },
        },
      ],
    });
  }

  private buildDowHourHeatmap(rows: EventsByDowHour[]): void {
    const t = this.chartTheme;
    const matrix: number[][] = Array.from({ length: 7 }, () => Array(24).fill(0));
    for (const r of rows) {
      if (r.dow >= 0 && r.dow < 7 && r.hour >= 0 && r.hour < 24) {
        matrix[r.dow][r.hour] = r.count;
      }
    }
    let maxVal = 1;
    const heatData: [number, number, number][] = [];
    for (let d = 0; d < 7; d++) {
      for (let h = 0; h < 24; h++) {
        const v = matrix[d][h];
        if (v > maxVal) maxVal = v;
        heatData.push([h, d, v]);
      }
    }
    const hours = Array.from({ length: 24 }, (_, i) => String(i).padStart(2, '0'));
    const dowLabels = [0, 1, 2, 3, 4, 5, 6].map((d) =>
      this.translate.instant(`ANALYTICS_PAGE.DOW_${d}`),
    );
    const tip = this.translate;
    this.dowHourHeatmapOptions.set({
      tooltip: {
        ...t.tooltipItem(),
        position: 'top',
        formatter: (params: unknown) => {
          const raw = (params as { value?: [number, number, number] }).value ?? [0, 0, 0];
          const hour = raw[0];
          const dow = raw[1];
          const cnt = raw[2];
          const dowL = tip.instant(`ANALYTICS_PAGE.DOW_${dow}`);
          return tip.instant('ANALYTICS_PAGE.HEATMAP_TOOLTIP', {
            dow: dowL,
            hour: String(hour).padStart(2, '0'),
            count: cnt,
          });
        },
      },
      grid: { height: '58%', top: '8%', left: '10%', right: '6%' },
      xAxis: {
        type: 'category',
        data: hours,
        splitArea: { show: true },
        axisLine: { lineStyle: { color: t.axisLine } },
        axisLabel: { color: t.axisLabel, fontSize: 9 },
      },
      yAxis: {
        type: 'category',
        data: dowLabels,
        splitArea: { show: true },
        axisLine: { lineStyle: { color: t.axisLine } },
        axisLabel: { color: t.axisLabel, fontSize: 10 },
      },
      visualMap: {
        min: 0,
        max: maxVal,
        calculable: true,
        orient: 'horizontal',
        left: 'center',
        bottom: '2%',
        inRange: { color: [t.tooltipBg, t.seriesCyan] },
        textStyle: { color: t.axisLabel },
      },
      series: [
        {
          name: this.translate.instant('DASHBOARD.CHART_Y_EVENTS'),
          type: 'heatmap',
          data: heatData,
          label: { show: false },
          emphasis: {
            itemStyle: { shadowBlur: 10, shadowColor: 'rgba(6, 182, 212, 0.45)' },
          },
        },
      ],
    });
  }

  private buildTopCamerasChart(data: TopCamera[]): void {
    const t = this.chartTheme;
    const colors = [...t.palette];
    if (!data.length) {
      this.topCamerasChartOptions.set({});
      return;
    }
    const sorted = [...data].sort((a, b) => a.count - b.count);
    const categories = sorted.map((d) => d.camera_name);
    const values = sorted.map((d) => d.count);
    this.topCamerasChartOptions.set({
      tooltip: t.tooltipAxis(),
      grid: { left: '28%', right: '10%', bottom: '10%', top: '8%' },
      xAxis: {
        type: 'value',
        axisLabel: { color: t.axisLabel },
        axisLine: { lineStyle: { color: t.axisLine } },
        splitLine: { lineStyle: { color: 'rgba(148,163,184,0.1)' } },
      },
      yAxis: {
        type: 'category',
        data: categories,
        axisLabel: { color: t.axisLabel, fontSize: 11 },
        axisLine: { lineStyle: { color: t.axisLine } },
      },
      series: [
        {
          type: 'bar',
          data: values.map((v, i) => ({
            value: v,
            itemStyle: {
              color: {
                type: 'linear',
                x: 0,
                y: 0,
                x2: 1,
                y2: 0,
                colorStops: [
                  { offset: 0, color: colors[(i + 2) % colors.length] + '33' },
                  { offset: 1, color: colors[(i + 2) % colors.length] },
                ],
              },
              borderRadius: [0, 4, 4, 0],
            },
          })),
          barWidth: '55%',
          label: { show: true, position: 'right', color: t.axisLabel, fontSize: 11 },
        },
      ],
    });
  }

  private buildHourlyChart(data: HourlyDistribution[]): void {
    const t = this.chartTheme;
    const hourMap = new Map<number, number>();
    for (const d of data) hourMap.set(d.hour, d.count);
    const hours = Array.from({ length: 24 }, (_, i) => i);
    const counts = hours.map((h) => hourMap.get(h) ?? 0);
    const labels = hours.map((h) => String(h).padStart(2, '0') + ':00');
    const maxCount = Math.max(1, ...counts);
    const tip = this.translate;

    this.hourlyChartOptions.set({
      tooltip: {
        ...t.tooltipAxis(),
        formatter: (params: unknown) => {
          const p = params as { name?: string; value?: number };
          return tip.instant('DASHBOARD.CHART_HOURLY_TOOLTIP', {
            hour: p.name ?? '',
            count: p.value ?? 0,
          });
        },
      },
      grid: { left: '8%', right: '5%', bottom: '12%', top: '10%' },
      xAxis: {
        type: 'category',
        data: labels,
        axisLabel: { color: t.axisLabel, fontSize: 10, interval: 1 },
        axisLine: { lineStyle: { color: t.axisLine } },
      },
      yAxis: {
        type: 'value',
        axisLabel: { color: t.axisLabel },
        axisLine: { lineStyle: { color: t.axisLine } },
        splitLine: { lineStyle: { color: 'rgba(148,163,184,0.1)' } },
      },
      series: [
        {
          type: 'bar',
          data: counts.map((v) => ({
            value: v,
            itemStyle: {
              color: {
                type: 'linear',
                x: 0,
                y: 0,
                x2: 0,
                y2: 1,
                colorStops: [
                  {
                    offset: 0,
                    color: v >= maxCount * 0.8 ? 'rgba(239,68,68,0.9)' : 'rgba(6,182,212,0.8)',
                  },
                  {
                    offset: 1,
                    color: v >= maxCount * 0.8 ? 'rgba(239,68,68,0.2)' : 'rgba(6,182,212,0.15)',
                  },
                ],
              },
              borderRadius: [4, 4, 0, 0],
            },
          })),
          barWidth: '60%',
        },
      ],
    });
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
