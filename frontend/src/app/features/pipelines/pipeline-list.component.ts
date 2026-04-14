import { Component, inject, OnInit, signal } from '@angular/core';
import { SlicePipe } from '@angular/common';
import { RouterLink } from '@angular/router';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule } from '@ngx-translate/core';
import { PipelineService } from '../../core/services/pipeline.service';
import { PipelineResponse } from '../../core/models';
import { PipelineDialogComponent } from './pipeline-dialog.component';

@Component({
  selector: 'app-pipeline-list',
  standalone: true,
  imports: [
    SlicePipe,
    RouterLink,
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatChipsModule,
    MatTooltipModule,
    TranslateModule,
  ],
  templateUrl: './pipeline-list.component.html',
})
export class PipelineListComponent implements OnInit {
  private pipelineService = inject(PipelineService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  pipelines = signal<PipelineResponse[]>([]);
  displayedColumns = ['pipeline', 'stream', 'location', 'status', 'actions'];

  /** Main title: camera → model, or short id if names missing. */
  primaryLabel(row: PipelineResponse): string {
    if (row.camera_name && row.model_name) {
      return `${row.camera_name} → ${row.model_name}`;
    }
    if (row.camera_name) return row.camera_name;
    if (row.model_name) return row.model_name;
    return row.id;
  }

  truncateUrl(url: string | null | undefined, max = 44): string {
    if (!url) return '—';
    const t = url.trim();
    if (t.length <= max) return t;
    return `${t.slice(0, max)}…`;
  }

  ngOnInit(): void { this.loadPipelines(); }

  loadPipelines(): void {
    this.pipelineService.list().subscribe({
      next: (data) => this.pipelines.set(data),
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to load pipelines', 'Error'),
    });
  }

  openDialog(pipeline?: PipelineResponse): void {
    this.dialog.open(PipelineDialogComponent, { width: 'min(800px, 96vw)', maxWidth: '96vw', data: pipeline ?? null })
      .afterClosed().subscribe((result) => { if (result) this.loadPipelines(); });
  }

  startPipeline(id: string): void {
    this.pipelineService.start(id).subscribe({
      next: () => { this.toastr.success('Pipeline started', 'Success'); this.loadPipelines(); },
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to start pipeline', 'Error'),
    });
  }

  stopPipeline(id: string): void {
    this.pipelineService.stop(id).subscribe({
      next: () => { this.toastr.success('Pipeline stopped', 'Success'); this.loadPipelines(); },
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to stop pipeline', 'Error'),
    });
  }

  deletePipeline(id: string): void {
    if (!confirm('Are you sure you want to delete this pipeline?')) return;
    this.pipelineService.update(id, { is_active: false } as any).subscribe({
      next: () => { this.toastr.success('Pipeline removed', 'Success'); this.loadPipelines(); },
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to delete pipeline', 'Error'),
    });
  }
}
