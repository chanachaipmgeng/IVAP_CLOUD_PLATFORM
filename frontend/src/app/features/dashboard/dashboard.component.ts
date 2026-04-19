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
    this.eventChartOptions.set({
      tooltip: { trigger: 'axis', backgroundColor: '#141b2d', borderColor: '#1e293b', textStyle: { color: '#e2e8f0' } },
      xAxis: {
        type: 'category',
        data: data.map(d => d.date.slice(5)),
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
        name: 'Detections',
        type: 'bar',
        data: data.map(d => d.count),
        itemStyle: {
          color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [
            { offset: 0, color: '#06b6d4' }, { offset: 1, color: '#8b5cf6' },
          ]},
          borderRadius: [4, 4, 0, 0],
        },
        barWidth: '50%',
      }],
      grid: { left: '10%', right: '5%', bottom: '15%', top: '15%' },
    });
  }

  private buildEventTypeChart(data: { event_type: string; count: number }[]): void {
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
        label: { show: true, formatter: '{b}: {c}', color: '#94a3b8', fontSize: 10 },
        emphasis: { itemStyle: { shadowBlur: 20, shadowColor: 'rgba(6,182,212,0.5)' } },
      }],
    });
  }

  private buildPipelineChart(data: { status: string; count: number }[]): void {
    const statusColors: Record<string, string> = {
      pending: '#f59e0b', handled: '#10b981', dismissed: '#64748b',
    };
    this.pipelineChartOptions.set({
      tooltip: { trigger: 'item', backgroundColor: '#141b2d', borderColor: '#1e293b', textStyle: { color: '#e2e8f0' } },
      series: [{
        type: 'pie',
        radius: ['55%', '75%'],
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
