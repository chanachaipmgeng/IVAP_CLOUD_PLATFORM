import { Component, inject, OnInit } from '@angular/core';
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

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [SlicePipe, MatCardModule, MatIconModule, NgxEchartsDirective],
  templateUrl: './dashboard.component.html',
})
export class DashboardComponent implements OnInit {
  private cameraService = inject(CameraService);
  private pipelineService = inject(PipelineService);
  private eventService = inject(EventService);
  private userService = inject(UserService);
  private tokenService = inject(TokenService);

  cameraCount = 0;
  cameras: CameraResponse[] = [];
  latestAlarms: EventResponse[] = [];
  activePipelines = 0;
  eventsToday = 0;
  userCount = 0;

  eventChartOptions: EChartsOption = {};
  pipelineChartOptions: EChartsOption = {};

  ngOnInit(): void {
    const companyId = this.tokenService.getCompanyId() ?? undefined;

    this.cameraService.list(companyId).subscribe({
      next: (cameras) => { this.cameras = cameras; this.cameraCount = cameras.length; },
    });

    this.pipelineService.list(companyId).subscribe({
      next: (pipelines) => {
        this.activePipelines = pipelines.filter((p) => p.status === 'running').length;
        this.buildPipelineChart(pipelines.length, this.activePipelines);
      },
    });

    this.eventService.list({ skip: 0, limit: 1 }).subscribe({
      next: (res) => (this.eventsToday = res.total),
    });

    this.eventService.list({ skip: 0, limit: 12 }).subscribe({
      next: (res) => (this.latestAlarms = res.items),
    });

    this.userService.list({ company_id: companyId, limit: 1 }).subscribe({
      next: (res) => (this.userCount = res.total),
    });

    this.buildEventChart();
  }

  private buildEventChart(): void {
    this.eventChartOptions = {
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
    };
  }

  private buildPipelineChart(total: number, active: number): void {
    this.pipelineChartOptions = {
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
    };
  }
}
