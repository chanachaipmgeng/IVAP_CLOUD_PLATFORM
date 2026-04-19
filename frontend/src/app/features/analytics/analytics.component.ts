import {
  Component,
  DestroyRef,
  ElementRef,
  inject,
  OnInit,
  signal,
  ViewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { CommonModule, DatePipe } from '@angular/common';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { MatDatepickerModule } from '@angular/material/datepicker';
import { MatNativeDateModule } from '@angular/material/core';
import { NgxEchartsDirective } from 'ngx-echarts';
import { EChartsOption } from 'echarts';
import * as echarts from 'echarts';
import { TranslateModule } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { forkJoin, finalize } from 'rxjs';
import { debounceTime, distinctUntilChanged } from 'rxjs/operators';

import { DashboardService, DashboardFilterOptions, EventsByDay, EventsByType, EventsByStatus, DashboardSummary } from '../../core/services/dashboard.service';
import { CameraService } from '../../core/services/camera.service';
import { PipelineService } from '../../core/services/pipeline.service';
import { ExportService } from '../../core/services/export.service';
import { TokenService } from '../../core/services/token.service';
import { CameraResponse, PipelineResponse } from '../../core/models';
import { SkeletonLoaderComponent } from '../../shared/components/skeleton-loader/skeleton-loader.component';

@Component({
  selector: 'app-analytics',
  standalone: true,
  imports: [
    CommonModule, ReactiveFormsModule, MatCardModule, MatIconModule, MatButtonModule,
    MatFormFieldModule, MatSelectModule, MatDatepickerModule, MatNativeDateModule,
    NgxEchartsDirective, SkeletonLoaderComponent, TranslateModule
  ],
  providers: [DatePipe],
  templateUrl: './analytics.component.html',
})
export class AnalyticsComponent implements OnInit {
  @ViewChild('chartTrendEl', { read: ElementRef }) chartTrendEl?: ElementRef<HTMLElement>;
  @ViewChild('chartTypeEl', { read: ElementRef }) chartTypeEl?: ElementRef<HTMLElement>;
  @ViewChild('chartStatusEl', { read: ElementRef }) chartStatusEl?: ElementRef<HTMLElement>;

  private fb = inject(FormBuilder);
  private destroyRef = inject(DestroyRef);
  private dashboardService = inject(DashboardService);
  private cameraService = inject(CameraService);
  private pipelineService = inject(PipelineService);
  private exportService = inject(ExportService);
  private tokenService = inject(TokenService);
  private toastr = inject(ToastrService);
  private datePipe = inject(DatePipe);

  loading = signal(true);
  
  // Data State
  summary = signal<DashboardSummary | null>(null);
  dailyData = signal<EventsByDay[]>([]);
  typeData = signal<EventsByType[]>([]);
  statusData = signal<EventsByStatus[]>([]);

  // Metadata State
  cameras = signal<CameraResponse[]>([]);
  pipelines = signal<PipelineResponse[]>([]);

  // Chart Options
  eventChartOptions = signal<EChartsOption>({});
  eventTypeChartOptions = signal<EChartsOption>({});
  eventStatusChartOptions = signal<EChartsOption>({});

  // Filter Form
  filterForm = this.fb.group({
    dateRange: ['30'], // default 30 days
    startDate: [null as Date | null],
    endDate: [null as Date | null],
    pipelineId: [''],
    cameraId: ['']
  });

  ngOnInit(): void {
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
  }

  get isCustomDateRange(): boolean {
    return this.filterForm.get('dateRange')?.value === 'custom';
  }

  onFilterChange() {
    // Will be picked up by valueChanges
  }

  private buildFilters(): DashboardFilterOptions {
    const vals = this.filterForm.value;
    const companyId = this.tokenService.getCompanyId() ?? undefined;
    const opts: DashboardFilterOptions = { company_id: companyId };

    if (vals.pipelineId) opts.pipeline_id = vals.pipelineId;
    if (vals.cameraId) opts.camera_id = vals.cameraId;

    if (vals.dateRange !== 'custom' && vals.dateRange) {
      opts.days = Number(vals.dateRange);
    } else if (vals.dateRange === 'custom' && vals.startDate && vals.endDate) {
      opts.start_date = vals.startDate.toISOString();
      opts.end_date = vals.endDate.toISOString();
    }

    return opts;
  }

  loadAnalyticsData(): void {
    this.loading.set(true);
    const companyId = this.tokenService.getCompanyId() ?? undefined;
    const filters = this.buildFilters();

    forkJoin({
      summary: this.dashboardService.getSummary(companyId, filters),
      eventsByDay: this.dashboardService.getEventsByDay(filters.days, companyId, filters),
      eventsByType: this.dashboardService.getEventsByType(filters.days, companyId, filters),
      eventsByStatus: this.dashboardService.getEventsByStatus(companyId, filters),
    }).pipe(
      finalize(() => this.loading.set(false))
    ).subscribe({
      next: (res) => {
        this.summary.set(res.summary);
        this.dailyData.set(res.eventsByDay);
        this.typeData.set(res.eventsByType);
        this.statusData.set(res.eventsByStatus);

        this.buildEventChart(res.eventsByDay);
        this.buildEventTypeChart(res.eventsByType);
        this.buildStatusChart(res.eventsByStatus);
      },
      error: (err) => {
        this.toastr.error('Failed to load analytics data', 'Error');
        console.error(err);
      }
    });
  }

  exportPdfReport(): void {
    const sum = this.summary();
    if (!sum) return;

    const dataRows = [
      ['Total Events', sum.total_events.toString()],
      ['Pending Alarms', sum.pending_events.toString()],
      ['Active Cameras', sum.active_cameras.toString()],
      ['Running Pipelines', sum.running_pipelines.toString()],
      ['', ''],
      ['Event Type', 'Count']
    ];

    this.typeData().forEach(d => {
      dataRows.push([d.event_type, d.count.toString()]);
    });

    dataRows.push(['', '']);
    dataRows.push(['Status', 'Count']);
    this.statusData().forEach(d => {
      dataRows.push([d.status, d.count.toString()]);
    });

    const reportTitle = `Analytics Report — ${this.datePipe.transform(new Date(), 'yyyy-MM-dd HH:mm')}`;
    const chartSnapshots = [
      this._chartSnapshot('Events trend', this.chartTrendEl),
      this._chartSnapshot('Event type distribution', this.chartTypeEl),
      this._chartSnapshot('Event status distribution', this.chartStatusEl),
    ].filter((x): x is { label: string; dataUrl: string } => x != null);

    this.exportService.exportAnalyticsReportPdf({
      columns: ['Metric', 'Value'],
      rows: dataRows,
      filename: 'analytics_report',
      title: reportTitle,
      subtitleLines: this._exportSubtitleLines(),
      chartSnapshots,
    });
    this.toastr.success('PDF exported.', 'Analytics');
  }

  exportExcelReport(): void {
    const sum = this.summary();
    if (!sum) return;
    const camId = this.filterForm.get('cameraId')?.value;
    const pipeId = this.filterForm.get('pipelineId')?.value;
    const camRow = camId ? this.cameras().find((c) => c.id === camId) : undefined;
    const camName = camRow?.name ?? (camId || 'All cameras');
    const pipeLabel = (() => {
      if (!pipeId) return 'All pipelines';
      const p = this.pipelines().find((x) => x.id === pipeId);
      return p ? `${p.camera_name ?? ''} → ${p.model_name ?? ''}`.trim() : pipeId;
    })();

    const summaryRows = [
      { metric: 'Total events', value: sum.total_events },
      { metric: 'Pending alarms', value: sum.pending_events },
      { metric: 'Active cameras', value: sum.active_cameras },
      { metric: 'Running pipelines', value: sum.running_pipelines },
    ];
    const metaRows = [
      { key: 'Period', value: this._exportFilterPeriodLine() },
      { key: 'Camera', value: camName },
      { key: 'Pipeline', value: pipeLabel },
      { key: 'Exported at', value: new Date().toISOString() },
    ];
    const byDay = this.dailyData().map((d) => ({ date: d.date, count: d.count }));
    const byType = this.typeData().map((d) => ({ event_type: d.event_type, count: d.count }));
    const byStatus = this.statusData().map((d) => ({ status: d.status, count: d.count }));

    this.exportService.exportAnalyticsWorkbook(
      [
        { name: 'Meta', rows: metaRows },
        { name: 'Summary', rows: summaryRows },
        { name: 'EventsByDay', rows: byDay.length ? byDay : [{ date: '', count: 0 }] },
        { name: 'EventsByType', rows: byType.length ? byType : [{ event_type: '', count: 0 }] },
        { name: 'EventsByStatus', rows: byStatus.length ? byStatus : [{ status: '', count: 0 }] },
      ],
      `analytics_report_${this.datePipe.transform(new Date(), 'yyyy-MM-dd')}`,
    );
    this.toastr.success('Excel exported.', 'Analytics');
  }

  private _exportFilterPeriodLine(): string {
    const vals = this.filterForm.value;
    if (vals.dateRange === 'custom' && vals.startDate && vals.endDate) {
      return `${this.datePipe.transform(vals.startDate, 'mediumDate')} — ${this.datePipe.transform(vals.endDate, 'mediumDate')}`;
    }
    const d = Number(vals.dateRange) || 30;
    return `Last ${d} days`;
  }

  private _exportSubtitleLines(): string[] {
    const vals = this.filterForm.value;
    const camId = vals.cameraId;
    const pipeId = vals.pipelineId;
    const camPick = camId ? this.cameras().find((c) => c.id === camId) : undefined;
    const cam = camPick?.name ?? (camId || 'All cameras');
    let pipe = 'All pipelines';
    if (pipeId) {
      const p = this.pipelines().find((x) => x.id === pipeId);
      pipe = p ? `${p.camera_name ?? ''} → ${p.model_name ?? ''}`.trim() : pipeId;
    }
    return [`Filters: ${this._exportFilterPeriodLine()}`, `Camera: ${cam}`, `Pipeline: ${pipe}`];
  }

  private _chartSnapshot(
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
        backgroundColor: '#141b2d',
      });
      return dataUrl ? { label, dataUrl } : null;
    } catch {
      return null;
    }
  }

  private buildEventChart(data: EventsByDay[]): void {
    this.eventChartOptions.set({
      tooltip: { trigger: 'axis', backgroundColor: '#141b2d', borderColor: '#1e293b', textStyle: { color: '#e2e8f0' } },
      xAxis: {
        type: 'category',
        data: data.map(d => d.date),
        axisLine: { lineStyle: { color: '#1e293b' } },
        axisLabel: { color: '#64748b' },
      },
      yAxis: {
        type: 'value', name: 'Events',
        axisLine: { lineStyle: { color: '#1e293b' } },
        axisLabel: { color: '#64748b' },
        splitLine: { lineStyle: { color: '#1e293b', type: 'dashed' } },
        nameTextStyle: { color: '#64748b' },
      },
      series: [{
        name: 'Events',
        type: 'line',
        smooth: true,
        data: data.map(d => d.count),
        itemStyle: { color: '#06b6d4' },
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
    const colors = ['#06b6d4', '#8b5cf6', '#f59e0b', '#10b981', '#ef4444', '#ec4899'];
    this.eventTypeChartOptions.set({
      tooltip: { trigger: 'item', backgroundColor: '#141b2d', borderColor: '#1e293b', textStyle: { color: '#e2e8f0' } },
      series: [{
        type: 'pie',
        radius: ['45%', '70%'],
        data: data.map((d, i) => ({
          value: d.count,
          name: d.event_type,
          itemStyle: { color: colors[i % colors.length] },
        })),
        label: { show: true, formatter: '{b}: {c} ({d}%)', color: '#94a3b8', fontSize: 10 },
        emphasis: { itemStyle: { shadowBlur: 20, shadowColor: 'rgba(6,182,212,0.5)' } },
      }],
    });
  }

  private buildStatusChart(data: EventsByStatus[]): void {
    const statusColors: Record<string, string> = {
      pending: '#f59e0b', handled: '#10b981', dismissed: '#64748b',
    };
    this.eventStatusChartOptions.set({
      tooltip: { trigger: 'item', backgroundColor: '#141b2d', borderColor: '#1e293b', textStyle: { color: '#e2e8f0' } },
      series: [{
        type: 'pie',
        radius: ['45%', '70%'],
        data: data.map(d => ({
          value: d.count,
          name: d.status,
          itemStyle: { color: statusColors[d.status] || '#334155' },
        })),
        label: { show: true, formatter: '{b}: {c}', color: '#94a3b8', fontSize: 11 },
        emphasis: { itemStyle: { shadowBlur: 20, shadowColor: 'rgba(6,182,212,0.5)' } },
      }],
    });
  }
}
