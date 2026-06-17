import {
  Component,
  DestroyRef,
  effect,
  ElementRef,
  inject,
  OnInit,
  signal,
  ViewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { CommonModule, DatePipe } from '@angular/common';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatSelectModule } from '@angular/material/select';
import { IvapFormFieldDirective } from '../../shared/components/ivap-form-field/ivap-form-field.directive';
import { MatFormFieldModule } from '@angular/material/form-field';
import { IVAP_FIELD_WIDTH_FILTER_LG_ROW } from '../../shared/components/ivap-form-field/ivap-form-field.constants';
import { NgxEchartsDirective } from 'ngx-echarts';
import type { EChartsOption } from 'echarts';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { forkJoin, finalize } from 'rxjs';
import { debounceTime, distinctUntilChanged } from 'rxjs/operators';

import {
  DashboardService,
  DashboardFilterOptions,
  EventsByDay,
  EventsByDayAndType,
  EventsByDowHour,
  EventsByType,
  EventsByStatus,
  DashboardSummary,
  TopCamera,
  TopPipeline,
  HourlyDistribution,
  SpatialHeatmapResponse,
  DwellTimeCamera,
  DwellTimeResponse,
} from '../../core/services/dashboard.service';
import { CameraService } from '../../core/services/camera.service';
import { PipelineService } from '../../core/services/pipeline.service';
import { ExportService } from '../../core/services/export.service';
import { TokenService } from '../../core/services/token.service';
import { CameraResponse, PipelineResponse } from '../../core/models';
import { SkeletonLoaderComponent } from '../../shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state.component';
import { StatisticsCardComponent } from '../../shared/components/statistics-card/statistics-card.component';
import { KpiGridComponent } from '../../shared/components/kpi-grid/kpi-grid.component';
import { ChartThemeService } from '../../core/services/chart-theme.service';
import { ThemeService } from '../../core/services/theme.service';
import { translateEventStatus, translateEventType } from '../../core/utils/event-type-label';
import {
  DateRangeFilterComponent,
  DateRangeFilterChange,
} from '../../shared/components/date-range-filter/date-range-filter.component';
import { ANALYTICS_DATE_RANGE_PROFILE } from '../../core/config/date-range-filter.config';
import {
  DateRangePreset,
  buildDashboardFilterDates,
  inclusiveEndDate,
  resolveActiveBounds,
  resolvePresetBounds,
} from '../../core/utils/date-range';

@Component({
  selector: 'app-analytics',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    CommonModule, ReactiveFormsModule, MatIconModule, MatButtonModule,
    MatSelectModule,
    NgxEchartsDirective,
    SkeletonLoaderComponent,
    EmptyStateComponent,
    StatisticsCardComponent,
    KpiGridComponent,
    TranslateModule,
    DateRangeFilterComponent,
    MatFormFieldModule,
    IvapFormFieldDirective,
  ],
  providers: [DatePipe],
  templateUrl: './analytics.component.html',
})
export class AnalyticsComponent implements OnInit {
  readonly fieldWidthLgRow = IVAP_FIELD_WIDTH_FILTER_LG_ROW;
  @ViewChild('chartTrendEl', { read: ElementRef }) chartTrendEl?: ElementRef<HTMLElement>;
  @ViewChild('chartTypeEl', { read: ElementRef }) chartTypeEl?: ElementRef<HTMLElement>;
  @ViewChild('chartStatusEl', { read: ElementRef }) chartStatusEl?: ElementRef<HTMLElement>;
  @ViewChild('chartRadarEl', { read: ElementRef }) chartRadarEl?: ElementRef<HTMLElement>;
  @ViewChild('chartHeatmapEl', { read: ElementRef }) chartHeatmapEl?: ElementRef<HTMLElement>;
  @ViewChild('chartTypeBarEl', { read: ElementRef }) chartTypeBarEl?: ElementRef<HTMLElement>;
  @ViewChild('chartStackedAreaEl', { read: ElementRef }) chartStackedAreaEl?: ElementRef<HTMLElement>;
  @ViewChild('chartTopCamerasEl', { read: ElementRef }) chartTopCamerasEl?: ElementRef<HTMLElement>;
  @ViewChild('chartHourlyEl', { read: ElementRef }) chartHourlyEl?: ElementRef<HTMLElement>;
  @ViewChild('chartSpatialEl', { read: ElementRef }) chartSpatialEl?: ElementRef<HTMLElement>;
  @ViewChild('chartDwellEl', { read: ElementRef }) chartDwellEl?: ElementRef<HTMLElement>;

  private fb = inject(FormBuilder);
  private destroyRef = inject(DestroyRef);
  private dashboardService = inject(DashboardService);
  private cameraService = inject(CameraService);
  private pipelineService = inject(PipelineService);
  private exportService = inject(ExportService);
  private tokenService = inject(TokenService);
  private toastr = inject(ToastrService);
  private datePipe = inject(DatePipe);
  private chartTheme = inject(ChartThemeService);
  private themeService = inject(ThemeService);
  private translate = inject(TranslateService);

  private readonly themeChartRefresh = effect(() => {
    this.themeService.theme();
    if (!this.loading()) {
      this.rebuildAnalyticsCharts();
    }
  });

  loading = signal(true);
  /** True when the aggregates fetch failed — inline error+retry over empty charts. */
  loadError = signal(false);

  // Data State
  summary = signal<DashboardSummary | null>(null);
  dailyData = signal<EventsByDay[]>([]);
  typeData = signal<EventsByType[]>([]);
  statusData = signal<EventsByStatus[]>([]);
  dowHourData = signal<EventsByDowHour[]>([]);
  dayAndTypeData = signal<EventsByDayAndType[]>([]);
  /** timezone ที่ API ใช้สำหรับ heatmap (แสดงใน subtitle) */
  heatmapTz = signal('UTC');

  // P4 Advanced Analytics data
  topCamerasData = signal<TopCamera[]>([]);
  topPipelinesData = signal<TopPipeline[]>([]);
  hourlyData = signal<HourlyDistribution[]>([]);

  // P5 Spatial Analytics data
  spatialHeatmapData = signal<SpatialHeatmapResponse | null>(null);
  dwellTimeData = signal<DwellTimeCamera[]>([]);

  // Metadata State
  cameras = signal<CameraResponse[]>([]);
  pipelines = signal<PipelineResponse[]>([]);

  // Chart Options
  eventChartOptions = signal<EChartsOption>({});
  eventTypeChartOptions = signal<EChartsOption>({});
  eventStatusChartOptions = signal<EChartsOption>({});
  eventTypeRadarOptions = signal<EChartsOption>({});
  dowHourHeatmapOptions = signal<EChartsOption>({});
  eventTypeBarOptions = signal<EChartsOption>({});
  stackedAreaOptions = signal<EChartsOption>({});
  topCamerasChartOptions = signal<EChartsOption>({});
  hourlyChartOptions = signal<EChartsOption>({});
  spatialHeatmapOptions = signal<EChartsOption>({});
  dwellTimeChartOptions = signal<EChartsOption>({});

  // Filter Form
  filterForm = this.fb.group({
    dateRange: ['30'],
    startDate: [null as Date | null],
    endDate: [null as Date | null],
    pipelineId: [''],
    cameraId: [''],
  });

  readonly analyticsDateProfile = ANALYTICS_DATE_RANGE_PROFILE;

  datePreset = signal<DateRangePreset>('30');
  dateStart = signal<Date | null>(null);
  dateEnd = signal<Date | null>(null);

  ngOnInit(): void {
    const initial = resolvePresetBounds('30');
    if (initial) {
      this.dateStart.set(initial.start);
      this.dateEnd.set(inclusiveEndDate(initial));
    }

    const companyId = this.tokenService.getCompanyId() ?? undefined;

    // Load available filters
    forkJoin({
      cameras: this.cameraService.list(companyId),
      pipelines: this.pipelineService.list()
    }).subscribe({
      next: (res) => {
        this.cameras.set(res.cameras);
        this.pipelines.set(res.pipelines);
      }
    });

    this.loadAnalyticsData();

    this.filterForm.valueChanges.pipe(
      debounceTime(400),
      distinctUntilChanged((a, b) => JSON.stringify(a) === JSON.stringify(b)),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe((vals) => {
      // If dateRange is 'custom', wait for both start and end date
      if (vals.dateRange === 'custom') {
        if (!vals.startDate || !vals.endDate) return;
      }
      this.loadAnalyticsData();
    });

    this.translate.onLangChange.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(() => {
      this.rebuildAnalyticsCharts();
    });
  }

  /** Rebuilds ECharts options from cached filter results (used after language change). */
  private rebuildAnalyticsCharts(): void {
    this.buildEventChart(this.dailyData());
    this.buildEventTypeChart(this.typeData());
    this.buildStatusChart(this.statusData());
    this.buildEventTypeRadarChart(this.typeData());
    this.buildDowHourHeatmap(this.dowHourData());
    this.buildEventTypeBarChart(this.typeData());
    this.buildStackedAreaChart(this.dailyData(), this.typeData(), this.dayAndTypeData());
    this.buildTopCamerasChart(this.topCamerasData());
    this.buildHourlyChart(this.hourlyData());
    this.buildSpatialHeatmap(this.spatialHeatmapData());
    this.buildDwellTimeChart(this.dwellTimeData());
  }

  onDateRangeChange(change: DateRangeFilterChange): void {
    this.datePreset.set(change.preset);
    this.dateStart.set(change.startDate);
    this.dateEnd.set(change.endDate);
    this.filterForm.patchValue({
      dateRange: change.preset,
      startDate: change.startDate,
      endDate: change.endDate,
    });
  }

  private buildFilters(): DashboardFilterOptions {
    const vals = this.filterForm.value;
    const companyId = this.tokenService.getCompanyId() ?? undefined;
    const opts: DashboardFilterOptions = { company_id: companyId };

    if (vals.pipelineId) opts.pipeline_id = vals.pipelineId;
    if (vals.cameraId) opts.camera_id = vals.cameraId;

    const preset = (vals.dateRange ?? '30') as DateRangePreset;
    Object.assign(
      opts,
      buildDashboardFilterDates(preset, vals.startDate ?? null, vals.endDate ?? null),
    );

    try {
      opts.heatmap_timezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    } catch {
      /* ignore */
    }

    return opts;
  }

  loadAnalyticsData(): void {
    this.loading.set(true);
    this.loadError.set(false);
    const companyId = this.tokenService.getCompanyId() ?? undefined;
    const filters = this.buildFilters();

    forkJoin({
      aggregates: this.dashboardService.getAggregates(companyId, filters),
    }).pipe(
      finalize(() => this.loading.set(false))
    ).subscribe({
      next: (res) => {
        const a = res.aggregates;
        this.summary.set(a.summary);
        this.dailyData.set(a.events_by_day);
        this.typeData.set(a.events_by_type);
        this.statusData.set(a.events_by_status);
        this.dowHourData.set(a.events_by_dow_hour ?? []);
        this.dayAndTypeData.set(a.events_by_day_and_type ?? []);
        this.heatmapTz.set(a.events_heatmap_timezone ?? 'UTC');
        this.topCamerasData.set(a.top_cameras ?? []);
        this.topPipelinesData.set(a.top_pipelines ?? []);
        this.hourlyData.set(a.hourly_distribution ?? []);

        this.rebuildAnalyticsCharts();

        // P5: Spatial analytics (separate calls — not in aggregates)
        this.dashboardService.getSpatialHeatmap(filters).subscribe({
          next: (sh) => {
            this.spatialHeatmapData.set(sh);
            this.buildSpatialHeatmap(sh);
          },
        });
        this.dashboardService.getDwellTime(filters).subscribe({
          next: (dt) => {
            this.dwellTimeData.set(dt.cameras);
            this.buildDwellTimeChart(dt.cameras);
          },
        });
      },
      error: (err) => {
        this.loadError.set(true);
        this.toastr.error(
          err.error?.detail || this.translate.instant('ANALYTICS_PAGE.LOAD_ERR'),
          this.translate.instant('COMMON.ERROR'),
        );
        // console.error(err); // Removed to prevent console leak in production
      }
    });
  }

  async exportPdfReport(): Promise<void> {
    const sum = this.summary();
    if (!sum) return;

    const { echarts } = await import('../../core/echarts/register-echarts');

    const dataRows = [
      [this.translate.instant('ANALYTICS_EXPORT.TOTAL_EVENTS'), sum.total_events.toString()],
      [this.translate.instant('ANALYTICS_EXPORT.PENDING_ALARMS'), sum.pending_events.toString()],
      [this.translate.instant('ANALYTICS_EXPORT.ACTIVE_CAMERAS'), sum.active_cameras.toString()],
      [this.translate.instant('ANALYTICS_EXPORT.RUNNING_PIPELINES'), sum.running_pipelines.toString()],
      ['', ''],
      [this.translate.instant('ANALYTICS_EXPORT.EVENT_TYPE'), this.translate.instant('ANALYTICS_EXPORT.COUNT')]
    ];

    this.typeData().forEach(d => {
      dataRows.push([d.event_type, d.count.toString()]);
    });

    dataRows.push(['', '']);
    dataRows.push([this.translate.instant('ANALYTICS_EXPORT.STATUS'), this.translate.instant('ANALYTICS_EXPORT.COUNT')]);
    this.statusData().forEach(d => {
      dataRows.push([d.status, d.count.toString()]);
    });

    const reportTitle = `Analytics Report — ${this.datePipe.transform(new Date(), 'yyyy-MM-dd HH:mm')}`;
    const chartSnapshots = [
      this._chartSnapshot(echarts, 'Events trend', this.chartTrendEl),
      this._chartSnapshot(echarts, 'Event type distribution', this.chartTypeEl),
      this._chartSnapshot(echarts, 'Event status distribution', this.chartStatusEl),
      this._chartSnapshot(echarts, 'Event type radar', this.chartRadarEl),
      this._chartSnapshot(echarts, 'DOW × hour heatmap', this.chartHeatmapEl),
      this._chartSnapshot(echarts, 'Event type bar', this.chartTypeBarEl),
      this._chartSnapshot(echarts, 'Stacked area by type', this.chartStackedAreaEl),
      this._chartSnapshot(echarts, 'Top cameras', this.chartTopCamerasEl),
      this._chartSnapshot(echarts, 'Hourly distribution', this.chartHourlyEl),
      this._chartSnapshot(echarts, 'Spatial heatmap', this.chartSpatialEl),
      this._chartSnapshot(echarts, 'Dwell time', this.chartDwellEl),
    ].filter((x): x is { label: string; dataUrl: string } => x != null);

    this.exportService.exportAnalyticsReportPdf({
      columns: [this.translate.instant('ANALYTICS_EXPORT.METRIC'), this.translate.instant('ANALYTICS_EXPORT.VALUE')],
      rows: dataRows,
      filename: 'analytics_report',
      title: reportTitle,
      subtitleLines: this._exportSubtitleLines(),
      chartSnapshots,
    });
    this.toastr.success(
      this.translate.instant('ANALYTICS_PAGE.EXPORT_PDF_SUCCESS'),
      this.translate.instant('NAV.ANALYTICS'),
    );
  }

  async exportChartsPng(): Promise<void> {
    const { echarts } = await import('../../core/echarts/register-echarts');
    const stamp = this.datePipe.transform(new Date(), 'yyyyMMdd_HHmm') ?? 'export';
    const targets: { label: string; host?: ElementRef<HTMLElement>; file: string }[] = [
      { label: 'trend', host: this.chartTrendEl, file: `analytics_trend_${stamp}.png` },
      { label: 'type', host: this.chartTypeEl, file: `analytics_event_type_${stamp}.png` },
      { label: 'status', host: this.chartStatusEl, file: `analytics_event_status_${stamp}.png` },
      { label: 'radar', host: this.chartRadarEl, file: `analytics_event_radar_${stamp}.png` },
      { label: 'heatmap', host: this.chartHeatmapEl, file: `analytics_dow_hour_${stamp}.png` },
      { label: 'type_bar', host: this.chartTypeBarEl, file: `analytics_type_bar_${stamp}.png` },
      { label: 'stacked_area', host: this.chartStackedAreaEl, file: `analytics_stacked_area_${stamp}.png` },
      { label: 'top_cameras', host: this.chartTopCamerasEl, file: `analytics_top_cameras_${stamp}.png` },
      { label: 'hourly', host: this.chartHourlyEl, file: `analytics_hourly_${stamp}.png` },
      { label: 'spatial', host: this.chartSpatialEl, file: `analytics_spatial_${stamp}.png` },
      { label: 'dwell', host: this.chartDwellEl, file: `analytics_dwell_${stamp}.png` },
    ];
    let n = 0;
    for (const t of targets) {
      const shot = this._chartSnapshot(echarts, t.label, t.host);
      if (shot?.dataUrl) {
        this._downloadDataUrl(shot.dataUrl, t.file);
        n++;
      }
    }
    if (n === 0) {
      this.toastr.warning(
        this.translate.instant('ANALYTICS_PAGE.EXPORT_PNG_EMPTY'),
        this.translate.instant('NAV.ANALYTICS'),
      );
    } else {
      this.toastr.success(
        this.translate.instant('ANALYTICS_PAGE.EXPORT_PNG_SUCCESS', { count: n }),
        this.translate.instant('NAV.ANALYTICS'),
      );
    }
  }

  private _downloadDataUrl(dataUrl: string, filename: string): void {
    const a = document.createElement('a');
    a.href = dataUrl;
    a.download = filename;
    a.rel = 'noopener';
    a.click();
  }

  exportExcelReport(): void {
    const sum = this.summary();
    if (!sum) return;
    const camId = this.filterForm.get('cameraId')?.value;
    const pipeId = this.filterForm.get('pipelineId')?.value;
    const camRow = camId ? this.cameras().find((c) => c.id === camId) : undefined;
    const camName = camRow?.name ?? (camId || this.translate.instant('ANALYTICS_EXPORT.ALL_CAMERAS'));
    const pipeLabel = (() => {
      if (!pipeId) return this.translate.instant('ANALYTICS_EXPORT.ALL_PIPELINES');
      const p = this.pipelines().find((x) => x.id === pipeId);
      return p ? `${p.camera_name ?? ''} → ${p.model_name ?? ''}`.trim() : pipeId;
    })();

    const summaryRows = [
      { metric: this.translate.instant('ANALYTICS_EXPORT.TOTAL_EVENTS'), value: sum.total_events },
      { metric: this.translate.instant('ANALYTICS_EXPORT.PENDING_ALARMS'), value: sum.pending_events },
      { metric: this.translate.instant('ANALYTICS_EXPORT.ACTIVE_CAMERAS'), value: sum.active_cameras },
      { metric: this.translate.instant('ANALYTICS_EXPORT.RUNNING_PIPELINES'), value: sum.running_pipelines },
    ];
    const metaRows = [
      { key: this.translate.instant('ANALYTICS_EXPORT.PERIOD'), value: this._exportFilterPeriodLine() },
      { key: this.translate.instant('ANALYTICS_EXPORT.CAMERA'), value: camName },
      { key: this.translate.instant('ANALYTICS_EXPORT.PIPELINE'), value: pipeLabel },
      { key: this.translate.instant('ANALYTICS_EXPORT.EXPORTED_AT'), value: new Date().toISOString() },
    ];
    const byDay = this.dailyData().map((d) => ({ date: d.date, count: d.count }));
    const byType = this.typeData().map((d) => ({ event_type: d.event_type, count: d.count }));
    const byStatus = this.statusData().map((d) => ({ status: d.status, count: d.count }));
    const byDowHour = this.dowHourData().map((d) => ({
      dow: d.dow,
      hour: d.hour,
      count: d.count,
    }));

    this.exportService.exportAnalyticsWorkbook(
      [
        { name: 'Meta', rows: metaRows },
        { name: 'Summary', rows: summaryRows },
        { name: 'EventsByDay', rows: byDay.length ? byDay : [{ date: '', count: 0 }] },
        { name: 'EventsByType', rows: byType.length ? byType : [{ event_type: '', count: 0 }] },
        { name: 'EventsByStatus', rows: byStatus.length ? byStatus : [{ status: '', count: 0 }] },
        {
          name: 'EventsByDowHour',
          rows: byDowHour.length ? byDowHour : [{ dow: '', hour: '', count: 0 }],
        },
      ],
      `analytics_report_${this.datePipe.transform(new Date(), 'yyyy-MM-dd')}`,
    );
    this.toastr.success(
      this.translate.instant('ANALYTICS_PAGE.EXPORT_EXCEL_SUCCESS'),
      this.translate.instant('NAV.ANALYTICS'),
    );
  }

  private _exportFilterPeriodLine(): string {
    const vals = this.filterForm.value;
    const preset = (vals.dateRange ?? '30') as DateRangePreset;
    if (preset === 'all') {
      return this.translate.instant('COMMON.DATE_ALL');
    }
    const bounds = resolveActiveBounds(
      preset,
      vals.startDate ?? null,
      vals.endDate ?? null,
    );
    if (!bounds) return this.translate.instant('COMMON.DATE_CUSTOM');
    if (preset === '7') return this.translate.instant('COMMON.DATE_7D');
    if (preset === '30') return this.translate.instant('COMMON.DATE_30D');
    if (preset === '90') return this.translate.instant('COMMON.DATE_90D');
    if (preset === '24h') return this.translate.instant('COMMON.DATE_24H');
    if (preset === 'this_month') return this.translate.instant('COMMON.DATE_THIS_MONTH');
    if (preset === 'last_month') return this.translate.instant('COMMON.DATE_LAST_MONTH');
    const end = inclusiveEndDate(bounds);
    return `${this.datePipe.transform(bounds.start, 'mediumDate')} — ${this.datePipe.transform(end, 'mediumDate')}`;
  }

  private _exportSubtitleLines(): string[] {
    const vals = this.filterForm.value;
    const camId = vals.cameraId;
    const pipeId = vals.pipelineId;
    const camPick = camId ? this.cameras().find((c) => c.id === camId) : undefined;
    const cam = camPick?.name ?? (camId || this.translate.instant('ANALYTICS_EXPORT.ALL_CAMERAS'));
    let pipe = this.translate.instant('ANALYTICS_EXPORT.ALL_PIPELINES');
    if (pipeId) {
      const p = this.pipelines().find((x) => x.id === pipeId);
      pipe = p ? `${p.camera_name ?? ''} → ${p.model_name ?? ''}`.trim() : pipeId;
    }
    return [`Filters: ${this._exportFilterPeriodLine()}`, `Camera: ${cam}`, `Pipeline: ${pipe}`];
  }

  private _chartSnapshot(
    echarts: typeof import('echarts/core'),
    label: string,
    host?: ElementRef<HTMLElement>,
  ): { label: string; dataUrl: string } | null {
    const el = host?.nativeElement;
    if (!el) return null;
    const inst = echarts.getInstanceByDom(el);
    if (!inst) return null;
    try {
      const dataUrl = inst.getDataURL({
        type: 'png',
        pixelRatio: 2,
        backgroundColor: this.chartTheme.tooltipBg,
      });
      return dataUrl ? { label, dataUrl } : null;
    } catch {
      return null;
    }
  }

  private buildEventChart(data: EventsByDay[]): void {
    const t = this.chartTheme;
    const cyan = t.seriesCyan;
    const yName = this.translate.instant('DASHBOARD.CHART_Y_EVENTS');
    const seriesName = this.translate.instant('DASHBOARD.CHART_TREND_SERIES');
    this.eventChartOptions.set({
      tooltip: t.tooltipAxis(),
      xAxis: t.xAxisCategory(data.map((d) => d.date)),
      yAxis: t.yAxisValue(yName),
      series: [{
        name: seriesName,
        type: 'line',
        smooth: true,
        data: data.map(d => d.count),
        itemStyle: { color: cyan },
        areaStyle: {
          color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [
            { offset: 0, color: 'rgba(6, 182, 212, 0.4)' }, { offset: 1, color: 'rgba(6, 182, 212, 0)' },
          ]}
        },
      }],
      grid: { left: '8%', right: '5%', bottom: '15%', top: '15%' },
    });
  }

  private buildEventTypeChart(data: EventsByType[]): void {
    const t = this.chartTheme;
    const colors = [...t.palette];
    const pieChrome = t.pieSeriesChrome();
    this.eventTypeChartOptions.set({
      tooltip: t.tooltipItem(),
      series: [{
        type: 'pie',
        radius: ['45%', '70%'],
        data: data.map((d, i) => ({
          value: d.count,
          name: translateEventType(this.translate, d.event_type),
          itemStyle: { color: colors[i % colors.length] },
        })),
        label: { show: true, formatter: '{b}: {c} ({d}%)', ...pieChrome.label },
        emphasis: pieChrome.emphasis,
      }],
    });
  }

  private buildEventTypeRadarChart(data: EventsByType[]): void {
    const t = this.chartTheme;
    const colors = [...t.palette];
    const names = data.map((d) => translateEventType(this.translate, d.event_type));
    const maxVal = Math.max(1, ...data.map((d) => d.count));
    this.eventTypeRadarOptions.set({
      tooltip: t.tooltipItem(),
      radar: {
        indicator: names.map((name, i) => ({
          name,
          max: maxVal,
          color: colors[i % colors.length],
        })),
        splitLine: { lineStyle: { color: 'rgba(148,163,184,0.25)' } },
        splitArea: { show: false },
        axisLine: { lineStyle: { color: 'rgba(148,163,184,0.35)' } },
      },
      series: [
        {
          type: 'radar',
          areaStyle: { opacity: 0.12 },
          lineStyle: { width: 2, color: t.seriesCyan },
          data: [
            {
              value: data.map((d) => d.count),
              name: this.translate.instant('DASHBOARD.CHART_Y_EVENTS'),
            },
          ],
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

  private buildStatusChart(data: EventsByStatus[]): void {
    const t = this.chartTheme;
    const pieChrome = t.pieSeriesChrome();
    this.eventStatusChartOptions.set({
      tooltip: t.tooltipItem(),
      series: [{
        type: 'pie',
        radius: ['45%', '70%'],
        data: data.map((d) => ({
          value: d.count,
          name: translateEventStatus(this.translate, d.status),
          itemStyle: { color: t.statusColors[d.status] || '#334155' },
        })),
        label: { show: true, formatter: '{b}: {c}', ...pieChrome.label },
        emphasis: pieChrome.emphasis,
      }],
    });
  }

  /** Horizontal bar chart: event types ranked by count. */
  private buildEventTypeBarChart(data: EventsByType[]): void {
    const t = this.chartTheme;
    const colors = [...t.palette];
    const sorted = [...data].sort((a, b) => a.count - b.count);
    const categories = sorted.map((d) => translateEventType(this.translate, d.event_type));
    const values = sorted.map((d) => d.count);
    this.eventTypeBarOptions.set({
      tooltip: t.tooltipAxis(),
      grid: { left: '32%', right: '8%', bottom: '10%', top: '8%' },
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
      series: [{
        type: 'bar',
        data: values.map((v, i) => ({
          value: v,
          itemStyle: {
            color: {
              type: 'linear', x: 0, y: 0, x2: 1, y2: 0,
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
      }],
    });
  }

  /** Stacked area: daily trend broken down by event type (real data from API). */
  private buildStackedAreaChart(
    dailyData: EventsByDay[],
    typeData: EventsByType[],
    dayAndTypeData?: EventsByDayAndType[],
  ): void {
    const t = this.chartTheme;
    const colors = [...t.palette];
    if (!dailyData.length || !typeData.length) {
      this.stackedAreaOptions.set({});
      return;
    }
    const dates = dailyData.map((d) => d.date);
    const eventTypes = typeData.map((et) => et.event_type);

    // Build per-type-per-day lookup from real data (or fallback to ratio)
    const useDayAndType = dayAndTypeData && dayAndTypeData.length > 0;
    const dayTypeLookup = new Map<string, number>();
    if (useDayAndType) {
      for (const row of dayAndTypeData) {
        dayTypeLookup.set(`${row.date}|${row.event_type}`, row.count);
      }
    }

    const totalsByType = typeData.reduce((acc, d) => acc + d.count, 0) || 1;

    const series = eventTypes.map((et, i) => {
      const translatedName = translateEventType(this.translate, et);
      let data: number[];
      if (useDayAndType) {
        // Real data: actual daily count per event type
        data = dates.map((date) => dayTypeLookup.get(`${date}|${et}`) ?? 0);
      } else {
        // Fallback: ratio approximation (legacy behavior)
        const ratio = (typeData.find((x) => x.event_type === et)?.count ?? 0) / totalsByType;
        data = dailyData.map((d) => Math.round(d.count * ratio));
      }
      return {
        name: translatedName,
        type: 'line' as const,
        stack: 'total',
        smooth: true,
        areaStyle: { opacity: 0.35 },
        emphasis: { focus: 'series' as const },
        data,
        lineStyle: { width: 1.5, color: colors[i % colors.length] },
        itemStyle: { color: colors[i % colors.length] },
      };
    });
    this.stackedAreaOptions.set({
      tooltip: { ...t.tooltipAxis(), trigger: 'axis' },
      legend: {
        data: eventTypes.map((d) => translateEventType(this.translate, d)),
        textStyle: { color: t.axisLabel, fontSize: 10 },
        bottom: 0,
        type: 'scroll',
      },
      grid: { left: '8%', right: '5%', bottom: '18%', top: '10%' },
      xAxis: t.xAxisCategory(dates),
      yAxis: t.yAxisValue(this.translate.instant('DASHBOARD.CHART_Y_EVENTS')),
      series,
    });
  }

  /** P4: Top-N Cameras horizontal bar chart. */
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
      series: [{
        type: 'bar',
        data: values.map((v, i) => ({
          value: v,
          itemStyle: {
            color: {
              type: 'linear', x: 0, y: 0, x2: 1, y2: 0,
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
      }],
    });
  }

  /** P4: Hourly event distribution bar chart (24h). */
  private buildHourlyChart(data: HourlyDistribution[]): void {
    const t = this.chartTheme;
    if (!data.length) {
      this.hourlyChartOptions.set({});
      return;
    }
    // Fill all 24 hours
    const hourMap = new Map<number, number>();
    for (const d of data) hourMap.set(d.hour, d.count);
    const hours = Array.from({ length: 24 }, (_, i) => i);
    const counts = hours.map((h) => hourMap.get(h) ?? 0);
    const labels = hours.map((h) => String(h).padStart(2, '0') + ':00');
    const maxCount = Math.max(1, ...counts);

    this.hourlyChartOptions.set({
      tooltip: {
        ...t.tooltipAxis(),
        formatter: (params: unknown) => {
          const p = params as { name?: string; value?: number };
          return `<b>${p.name}</b><br/>Events: ${p.value}`;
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
      series: [{
        type: 'bar',
        data: counts.map((v) => ({
          value: v,
          itemStyle: {
            color: {
              type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
              colorStops: [
                { offset: 0, color: v >= maxCount * 0.8 ? 'rgba(239,68,68,0.9)' : 'rgba(6,182,212,0.8)' },
                { offset: 1, color: v >= maxCount * 0.8 ? 'rgba(239,68,68,0.2)' : 'rgba(6,182,212,0.15)' },
              ],
            },
            borderRadius: [4, 4, 0, 0],
          },
        })),
        barWidth: '60%',
      }],
    });
  }

  /** P5: Spatial heatmap — NxN grid of detection centroids. */
  private buildSpatialHeatmap(data: SpatialHeatmapResponse | null): void {
    const t = this.chartTheme;
    if (!data || !data.cells.length) {
      this.spatialHeatmapOptions.set({});
      return;
    }
    const N = data.grid_size;
    const heatData: [number, number, number][] = data.cells.map((c) => [c.col, c.row, c.count]);
    const xLabels = Array.from({ length: N }, (_, i) => String(i));
    const yLabels = Array.from({ length: N }, (_, i) => String(i));

    this.spatialHeatmapOptions.set({
      tooltip: {
        ...t.tooltipItem(),
        position: 'top',
        formatter: (params: unknown) => {
          const raw = (params as { value?: [number, number, number] }).value ?? [0, 0, 0];
          return `Zone (${raw[0]}, ${raw[1]})<br/>Detections: <b>${raw[2]}</b>`;
        },
      },
      grid: { height: '75%', top: '5%', left: '5%', right: '8%' },
      xAxis: {
        type: 'category',
        data: xLabels,
        splitArea: { show: true },
        axisLine: { lineStyle: { color: t.axisLine } },
        axisLabel: { show: false },
      },
      yAxis: {
        type: 'category',
        data: yLabels,
        splitArea: { show: true },
        axisLine: { lineStyle: { color: t.axisLine } },
        axisLabel: { show: false },
      },
      visualMap: {
        min: 0,
        max: data.max_count || 1,
        calculable: true,
        orient: 'horizontal',
        left: 'center',
        bottom: '2%',
        inRange: {
          color: ['#0f172a', '#164e63', '#06b6d4', '#f59e0b', '#ef4444'],
        },
        textStyle: { color: t.axisLabel },
      },
      series: [{
        name: 'Detections',
        type: 'heatmap',
        data: heatData,
        label: { show: false },
        emphasis: {
          itemStyle: { shadowBlur: 10, shadowColor: 'rgba(6,182,212,0.5)' },
        },
      }],
    });
  }

  /** P5: Dwell time per camera — horizontal bar chart. */
  private buildDwellTimeChart(cameras: DwellTimeCamera[]): void {
    const t = this.chartTheme;
    if (!cameras.length) {
      this.dwellTimeChartOptions.set({});
      return;
    }
    const sorted = [...cameras].sort((a, b) => a.avg_dwell_seconds - b.avg_dwell_seconds);
    const names = sorted.map((c) => c.camera_name);
    const values = sorted.map((c) => Math.round(c.avg_dwell_seconds));

    this.dwellTimeChartOptions.set({
      tooltip: {
        ...t.tooltipAxis(),
        formatter: (params: unknown) => {
          const p = params as { name?: string; value?: number; dataIndex?: number };
          const cam = sorted[p.dataIndex ?? 0];
          if (!cam) return '';
          return `<b>${cam.camera_name}</b><br/>
            Avg dwell: ${this._formatDuration(cam.avg_dwell_seconds)}<br/>
            Total: ${this._formatDuration(cam.total_dwell_seconds)}<br/>
            Sessions: ${cam.sessions}`;
        },
      },
      grid: { left: '28%', right: '10%', bottom: '10%', top: '8%' },
      xAxis: {
        type: 'value',
        name: 'Seconds',
        axisLabel: { color: t.axisLabel },
        axisLine: { lineStyle: { color: t.axisLine } },
        splitLine: { lineStyle: { color: 'rgba(148,163,184,0.1)' } },
        nameTextStyle: { color: t.nameText },
      },
      yAxis: {
        type: 'category',
        data: names,
        axisLabel: { color: t.axisLabel, fontSize: 11 },
        axisLine: { lineStyle: { color: t.axisLine } },
      },
      series: [{
        type: 'bar',
        data: values.map((v, i) => ({
          value: v,
          itemStyle: {
            color: {
              type: 'linear', x: 0, y: 0, x2: 1, y2: 0,
              colorStops: [
                { offset: 0, color: 'rgba(139,92,246,0.2)' },
                { offset: 1, color: '#8b5cf6' },
              ],
            },
            borderRadius: [0, 4, 4, 0],
          },
        })),
        barWidth: '55%',
        label: {
          show: true,
          position: 'right',
          color: t.axisLabel,
          fontSize: 11,
          formatter: (params: unknown) => {
            const v = (params as { value?: number }).value ?? 0;
            return this._formatDuration(v);
          },
        },
      }],
    });
  }

  private _formatDuration(seconds: number): string {
    if (seconds < 60) return `${Math.round(seconds)}s`;
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s`;
    const h = Math.floor(seconds / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    return `${h}h ${m}m`;
  }
}
