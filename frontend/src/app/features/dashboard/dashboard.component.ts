import { Component, DestroyRef, inject, OnInit, signal, computed } from '@angular/core';
import { DatePipe, SlicePipe } from '@angular/common';
import { Router } from '@angular/router';
import { MatDialog } from '@angular/material/dialog';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatTooltipModule } from '@angular/material/tooltip';
import { NgxEchartsDirective } from 'ngx-echarts';
import { EChartsOption } from 'echarts';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { forkJoin, finalize, interval } from 'rxjs';
import { switchMap } from 'rxjs/operators';
import { CameraService } from '../../core/services/camera.service';
import { CameraResponse, EventResponse } from '../../core/models';
import { EventService } from '../../core/services/event.service';
import { UserService } from '../../core/services/user.service';
import { TokenService } from '../../core/services/token.service';
import { DashboardService } from '../../core/services/dashboard.service';
import { SkeletonLoaderComponent } from '../../shared/components/skeleton-loader/skeleton-loader.component';
import { resolveApiMediaUrl } from '../../core/utils/api-media-url';
import { EventDetailDialogComponent } from '../events/event-detail-dialog.component';
import { TranslateModule } from '@ngx-translate/core';
import { ChartThemeService } from '../../core/services/chart-theme.service';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [
    DatePipe,
    SlicePipe,
    MatCardModule,
    MatIconModule,
    MatButtonModule,
    MatTooltipModule,
    NgxEchartsDirective,
    SkeletonLoaderComponent,
    TranslateModule,
  ],
  templateUrl: './dashboard.component.html',
})
export class DashboardComponent implements OnInit {
  private cameraService = inject(CameraService);
  private eventService = inject(EventService);
  private userService = inject(UserService);
  private dashboardService = inject(DashboardService);
  private tokenService = inject(TokenService);
  private destroyRef = inject(DestroyRef);
  private router = inject(Router);
  private dialog = inject(MatDialog);
  private chartTheme = inject(ChartThemeService);

  // Loading states
  loading = signal(true);       // initial skeleton load
  refreshing = signal(false);   // background refresh (ปุ่มหมุน)
  lastRefreshedAt = signal<Date | null>(null);

  // Data signals
  cameraCount = signal(0);
  cameras = signal<CameraResponse[]>([]);
  latestAlarms = signal<EventResponse[]>([]);
  activePipelines = signal(0);
  eventsToday = signal(0);
  pendingEvents = signal(0);
  userCount = signal(0);
  faceEvents24h = signal(0);

  // Chart signals
  eventChartOptions = signal<EChartsOption>({});
  pipelineChartOptions = signal<EChartsOption>({});
  eventTypeChartOptions = signal<EChartsOption>({});

  // ── Computed progress bar percentages (ข้อมูลจริง) ──

  /** % กล้องที่ active จาก total */
  cameraProgressPct = computed(() => {
    const total = this.cameras().length;
    return total > 0 ? Math.round((this.cameraCount() / total) * 100) : 0;
  });

  /** % pipeline ที่รันอยู่ เทียบกับจำนวนกล้องทั้งหมด */
  pipelineProgressPct = computed(() => {
    const total = this.cameras().length;
    return total > 0 ? Math.min(100, Math.round((this.activePipelines() / total) * 100)) : 0;
  });

  /** % event ที่ยัง pending จาก events ทั้งหมด */
  pendingProgressPct = computed(() => {
    const total = this.eventsToday();
    return total > 0 ? Math.round((this.pendingEvents() / total) * 100) : 0;
  });

  /** Scale face events: cap ที่ 200 events = 100% */
  faceProgressPct = computed(() => Math.min(100, Math.round((this.faceEvents24h() / 200) * 100)));

  ngOnInit(): void {
    // โหลดครั้งแรก (แสดง skeleton)
    this.loadData(true);

    // Auto-refresh ทุก 60 วินาที (ไม่แสดง skeleton ซ้ำ)
    interval(60_000)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.loadData(false));
  }

  /** Manual refresh จากปุ่ม */
  refresh(): void {
    this.loadData(false);
  }

  private loadData(isInitial: boolean): void {
    if (isInitial) {
      this.loading.set(true);
    } else {
      this.refreshing.set(true);
    }

    const companyId = this.tokenService.getCompanyId() ?? undefined;
    const since24h = new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString();

    forkJoin({
      summary: this.dashboardService.getSummary(companyId),
      eventsByDay: this.dashboardService.getEventsByDay(7, companyId),
      eventsByType: this.dashboardService.getEventsByType(30, companyId),
      eventsByStatus: this.dashboardService.getEventsByStatus(companyId),
      cameras: this.cameraService.list(companyId),
      alarms: this.eventService.list({ skip: 0, limit: 12 }),
      users: this.userService.list({ company_id: companyId, skip: 0, limit: 1 }),
      face24h: this.eventService.listFaces({ skip: 0, limit: 1, start_date: since24h }),
    }).pipe(
      finalize(() => {
        this.loading.set(false);
        this.refreshing.set(false);
      })
    ).subscribe({
      next: (res) => {
        this.cameraCount.set(res.summary.active_cameras);
        this.activePipelines.set(res.summary.running_pipelines);
        this.eventsToday.set(res.summary.total_events);
        this.pendingEvents.set(res.summary.pending_events);
        this.userCount.set(res.users.total);
        this.faceEvents24h.set(res.face24h.total);
        this.cameras.set(res.cameras);
        this.latestAlarms.set(res.alarms.items);
        this.lastRefreshedAt.set(new Date());

        this.buildEventChart(res.eventsByDay);
        this.buildEventTypeChart(res.eventsByType);
        this.buildPipelineChart(res.eventsByStatus);
      }
    });
  }

  navigateTo(path: string): void {
    this.router.navigate([path]);
  }

  snapshotUrl(url: string | null | undefined): string | null {
    return resolveApiMediaUrl(url);
  }

  openEventDetail(alarm: EventResponse): void {
    this.dialog.open(EventDetailDialogComponent, {
      width: 'min(720px, 96vw)',
      maxHeight: '90vh',
      data: alarm,
      autoFocus: false,
    });
  }

  private buildEventChart(data: { date: string; count: number }[]): void {
    const t = this.chartTheme;
    this.eventChartOptions.set({
      tooltip: t.tooltipAxis(),
      xAxis: t.xAxisCategory(data.map((d) => d.date.slice(5))),
      yAxis: t.yAxisValue('Events'),
      series: [{
        name: 'Detections',
        type: 'bar',
        data: data.map(d => d.count),
        itemStyle: {
          color: t.barGradient,
          borderRadius: [4, 4, 0, 0],
        },
        barWidth: '50%',
      }],
      grid: { left: '10%', right: '5%', bottom: '15%', top: '15%' },
    });
  }

  private buildEventTypeChart(data: { event_type: string; count: number }[]): void {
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
          name: d.event_type,
          itemStyle: { color: colors[i % colors.length] },
        })),
        label: { show: true, formatter: '{b}: {c}', ...pieChrome.label },
        emphasis: pieChrome.emphasis,
      }],
    });
  }

  private buildPipelineChart(data: { status: string; count: number }[]): void {
    const t = this.chartTheme;
    const statusColors: Record<string, string> = {
      pending: '#f59e0b', handled: '#10b981', dismissed: '#64748b',
    };
    const pieChrome = t.pieSeriesChrome();
    this.pipelineChartOptions.set({
      tooltip: t.tooltipItem(),
      series: [{
        type: 'pie',
        radius: ['55%', '75%'],
        data: data.map(d => ({
          value: d.count,
          name: d.status,
          itemStyle: { color: statusColors[d.status] || '#334155' },
        })),
        label: { show: true, formatter: '{b}: {c}', ...pieChrome.label },
        emphasis: pieChrome.emphasis,
      }],
    });
  }
}
