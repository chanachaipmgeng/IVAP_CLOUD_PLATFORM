import { Component, inject, OnInit, signal } from '@angular/core';
import { SlicePipe } from '@angular/common';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { NgxEchartsDirective } from 'ngx-echarts';
import { EChartsOption } from 'echarts';
import { CameraService } from '../../core/services/camera.service';
import { CameraResponse, EventResponse } from '../../core/models';
import { PipelineService } from '../../core/services/pipeline.service';
import { EventService } from '../../core/services/event.service';
import { UserService } from '../../core/services/user.service';
import { TokenService } from '../../core/services/token.service';
import { SkeletonLoaderComponent } from '../../shared/components/skeleton-loader/skeleton-loader.component';
import { forkJoin, finalize } from 'rxjs';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [SlicePipe, MatCardModule, MatIconModule, NgxEchartsDirective, SkeletonLoaderComponent],
  templateUrl: './dashboard.component.html',
})
export class DashboardComponent implements OnInit {
  private cameraService = inject(CameraService);
  private pipelineService = inject(PipelineService);
  private eventService = inject(EventService);
  private userService = inject(UserService);
  private tokenService = inject(TokenService);

  loading = signal(true);
  cameraCount = signal(0);
  cameras = signal<CameraResponse[]>([]);
  latestAlarms = signal<EventResponse[]>([]);
  activePipelines = signal(0);
  eventsToday = signal(0);
  userCount = signal(0);

  eventChartOptions = signal<EChartsOption>({});
  pipelineChartOptions = signal<EChartsOption>({});

  ngOnInit(): void {
    const companyId = this.tokenService.getCompanyId() ?? undefined;

    forkJoin({
      cameras: this.cameraService.list(companyId),
      pipelines: this.pipelineService.list(companyId),
      eventsCount: this.eventService.list({ skip: 0, limit: 1 }),
      alarms: this.eventService.list({ skip: 0, limit: 12 }),
      users: this.userService.list({ company_id: companyId, limit: 1 })
    }).pipe(
      finalize(() => this.loading.set(false))
    ).subscribe({
      next: (res) => {
        this.cameras.set(res.cameras);
        this.cameraCount.set(res.cameras.length);

        const active = res.pipelines.filter((p) => p.status === 'running').length;
        this.activePipelines.set(active);
        this.buildPipelineChart(res.pipelines.length, active);

        this.eventsToday.set(res.eventsCount.total);
        this.latestAlarms.set(res.alarms.items);
        this.userCount.set(res.users.total);
      }
    });

    this.buildEventChart();
  }

  private buildEventChart(): void {
    this.eventChartOptions.set({
      tooltip: { trigger: 'axis', backgroundColor: '#141b2d', borderColor: '#1e293b', textStyle: { color: '#e2e8f0' } },
      xAxis: {
        type: 'category',
        data: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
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
      series: [
        {
          name: 'Detections',
          type: 'bar',
          data: [0, 0, 0, 0, 0, 0, 0],
          itemStyle: {
            color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [
              { offset: 0, color: '#06b6d4' }, { offset: 1, color: '#8b5cf6' },
            ]},
            borderRadius: [4, 4, 0, 0],
          },
          barWidth: '50%',
        },
      ],
      grid: { left: '10%', right: '5%', bottom: '15%', top: '15%' },
    });
  }

  private buildPipelineChart(total: number, active: number): void {
    this.pipelineChartOptions.set({
      tooltip: { trigger: 'item', backgroundColor: '#141b2d', borderColor: '#1e293b', textStyle: { color: '#e2e8f0' } },
      series: [
        {
          type: 'pie',
          radius: ['55%', '75%'],
          data: [
            { value: active, name: 'Running', itemStyle: { color: '#10b981', shadowColor: 'rgba(16,185,129,0.4)', shadowBlur: 10 } },
            { value: total - active, name: 'Stopped', itemStyle: { color: '#334155' } },
          ],
          label: { show: true, formatter: '{b}: {c}', color: '#94a3b8', fontSize: 11 },
          emphasis: { itemStyle: { shadowBlur: 20, shadowColor: 'rgba(6,182,212,0.5)' } },
        },
      ],
    });
  }
}
