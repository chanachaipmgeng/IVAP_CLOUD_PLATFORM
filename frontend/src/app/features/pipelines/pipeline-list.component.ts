import { Component, inject, OnInit } from '@angular/core';
import { SlicePipe } from '@angular/common';
import { RouterLink } from '@angular/router';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { PipelineService } from '../../core/services/pipeline.service';
import { PipelineResponse } from '../../core/models';

@Component({
  selector: 'app-pipeline-list',
  standalone: true,
  imports: [SlicePipe, RouterLink, MatTableModule, MatButtonModule, MatIconModule, MatChipsModule],
  templateUrl: './pipeline-list.component.html',
})
export class PipelineListComponent implements OnInit {
  private pipelineService = inject(PipelineService);
  pipelines: PipelineResponse[] = [];
  displayedColumns = ['camera_id', 'model_id', 'status', 'actions'];

  ngOnInit(): void {
    this.loadPipelines();
  }

  loadPipelines(): void {
    this.pipelineService.list().subscribe({
      next: (data) => (this.pipelines = data),
    });
  }

  startPipeline(id: string): void {
    this.pipelineService.start(id).subscribe({ next: () => this.loadPipelines() });
  }

  stopPipeline(id: string): void {
    this.pipelineService.stop(id).subscribe({ next: () => this.loadPipelines() });
  }
}
