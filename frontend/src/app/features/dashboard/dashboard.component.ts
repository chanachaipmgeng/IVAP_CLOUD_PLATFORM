import { Component, inject, OnInit } from '@angular/core';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { NgxEchartsDirective } from 'ngx-echarts';
import { EChartsOption } from 'echarts';
import { CameraService } from '../../core/services/camera.service';
import { PipelineService } from '../../core/services/pipeline.service';
import { EventService } from '../../core/services/event.service';
import { UserService } from '../../core/services/user.service';
import { TokenService } from '../../core/services/token.service';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [MatCardModule, MatIconModule, NgxEchartsDirective],
  templateUrl: './dashboard.component.html',
})
export class DashboardComponent implements OnInit {
  private cameraService = inject(CameraService);
  private pipelineService = inject(PipelineService);
  private eventService = inject(EventService);
  private userService = inject(UserService);
  private tokenService = inject(TokenService);

  cameraCount = 0;
  activePipelines = 0;
  eventsToday = 0;
  userCount = 0;

  eventChartOptions: EChartsOption = {};
  pipelineChartOptions: EChartsOption = {};

  ngOnInit(): void {
    const companyId = this.tokenService.getCompanyId() ?? undefined;

    this.cameraService.list(companyId).subscribe({
      next: (cameras) => (this.cameraCount = cameras.length),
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

    this.userService.list({ company_id: companyId, limit: 1 }).subscribe({
      next: (res) => (this.userCount = res.total),
    });

    this.buildEventChart();
  }

  private buildEventChart(): void {
    this.eventChartOptions = {
      tooltip: { trigger: 'axis' },
      xAxis: {
        type: 'category',
        data: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
      },
      yAxis: { type: 'value', name: 'Events' },
      series: [
        {
          name: 'Detections',
          type: 'bar',
          data: [0, 0, 0, 0, 0, 0, 0],
          itemStyle: { color: '#6366f1' },
          barWidth: '50%',
        },
      ],
      grid: { left: '10%', right: '5%', bottom: '15%', top: '15%' },
    };
  }

  private buildPipelineChart(total: number, active: number): void {
    this.pipelineChartOptions = {
      tooltip: { trigger: 'item' },
      series: [
        {
          type: 'pie',
          radius: ['50%', '70%'],
          data: [
            { value: active, name: 'Running', itemStyle: { color: '#22c55e' } },
            { value: total - active, name: 'Stopped', itemStyle: { color: '#94a3b8' } },
          ],
          label: { show: true, formatter: '{b}: {c}' },
        },
      ],
    };
  }
}
