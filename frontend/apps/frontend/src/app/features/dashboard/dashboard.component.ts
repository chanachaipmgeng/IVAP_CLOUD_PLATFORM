import { Component, DestroyRef, effect, inject, OnInit, signal, computed } from '@angular/core';
import { DatePipe, DecimalPipe } from '@angular/common';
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
import { CameraResponse, EventResponse } from '../../core/models';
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
import { WelcomeWizardComponent } from '../../shared/components/welcome-wizard/welcome-wizard.component';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ChartThemeService } from '../../core/services/chart-theme.service';
import { ThemeService } from '../../core/services/theme.service';
import { ToastrService } from 'ngx-toastr';
import { translateEventStatus, translateEventType } from '../../core/utils/event-type-label';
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
import { SetupChecklistComponent } from '../../shared/components/setup-checklist/setup-checklist.component';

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
  ],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.scss',
})
export class DashboardComponent implements OnInit {
  private cameraService = inject(CameraService);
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


  /** Toasts + sound on new detection events (persisted). */
  detectionAlertsEnabled = signal(true);

  /** true เมื่อได้รับ PIPELINE_* event ผ่าน WebSocket */
  wsLive = signal(false);

  loading = signal(true);
  refreshing = signal(false);
  lastRefreshedAt = signal<Date | null>(null);
  
  /** Currently selected dashboard range in days */
  dashboardDays = signal(7);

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
  pipelineChartOptions = signal<EChartsOption>({});
  eventTypeChartOptions = signal<EChartsOption>({});

  /** Last aggregate slices used for charts — rebuilt on language change without refetching. */
  private chartSourceEventsByDay = signal<{ date: string; count: number }[] | undefined>(undefined);
  private chartSourceEventsByType = signal<{ event_type: string; count: number }[] | undefined>(undefined);
  private chartSourceEventsByStatus = signal<{ status: string; count: number }[] | undefined>(undefined);

  onlineCamerasCount = computed(() => this.cameras().filter((c) => c.is_active).length);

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
            // Detection event from Worker — increment event counters real-time
            this.eventsToday.update((n) => n + 1);
            this.pendingEvents.update((n) => n + 1);
            this._notifyLiveDetection(event);
          }
        },
        error: () => this.wsLive.set(false),
      });
  }


  refresh(): void {
    this.loadData(false);
  }

  onDaysChange(days: number): void {
    this.dashboardDays.set(days);
    this.loadData(true); // show loader when date range changes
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

    forkJoin({
      aggregates: this.dashboardService.getAggregates(companyId, { days: currentDays, type_days: currentDays }),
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

          this.chartSourceEventsByDay.set(res.aggregates.events_by_day);
          this.chartSourceEventsByType.set(res.aggregates.events_by_type);
          this.chartSourceEventsByStatus.set(res.aggregates.events_by_status);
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

  /** Localized event row status for alarm wall and status pie. */
  eventStatusLabel(status: string | null | undefined): string {
    return translateEventStatus(this.translate, status);
  }

  /** Re-applies chart options using current `TranslateService` language (labels, axes, pie names). */
  private rebuildChartsFromCachedSources(): void {
    const byDay = this.chartSourceEventsByDay();
    const byType = this.chartSourceEventsByType();
    const byStatus = this.chartSourceEventsByStatus();
    if (byDay !== undefined) {
      this.buildEventChart(byDay);
    }
    if (byType !== undefined) {
      this.buildEventTypeChart(byType);
    }
    if (byStatus !== undefined) {
      this.buildPipelineChart(byStatus);
    }
  }

  private buildEventChart(data: { date: string; count: number }[]): void {
    const t = this.chartTheme;
    const yName = this.translate.instant('DASHBOARD.CHART_Y_EVENTS');
    const seriesName = this.translate.instant('DASHBOARD.CHART_SERIES_DETECTIONS');
    this.eventChartOptions.set({
      tooltip: t.tooltipAxis(),
      xAxis: t.xAxisCategory(data.map((d) => d.date.slice(5))),
      yAxis: t.yAxisValue(yName),
      series: [
        {
          name: seriesName,
          type: 'bar',
          data: data.map((d) => d.count),
          itemStyle: {
            color: t.barGradient,
            borderRadius: [4, 4, 0, 0],
          },
          barWidth: '50%',
        },
      ],
      grid: { left: '10%', right: '5%', bottom: '15%', top: '15%' },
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

  private buildPipelineChart(data: { status: string; count: number }[]): void {
    const t = this.chartTheme;
    const statusColors: Record<string, string> = {
      pending: '#f59e0b',
      handled: '#10b981',
      dismissed: '#64748b',
    };
    const pieChrome = t.pieSeriesChrome();
    this.pipelineChartOptions.set({
      tooltip: t.tooltipItem(),
      series: [
        {
          type: 'pie',
          radius: ['55%', '75%'],
          data: data.map((d) => ({
            value: d.count,
            name: this.eventStatusLabel(d.status),
            itemStyle: { color: statusColors[d.status] || '#334155' },
          })),
          label: { show: true, formatter: '{b}: {c}', ...pieChrome.label },
          emphasis: pieChrome.emphasis,
        },
      ],
    });
  }
}
