import { Component, inject, OnInit, signal, OnDestroy } from '@angular/core';
import { DatePipe } from '@angular/common';
import { RouterLink } from '@angular/router';
import { TranslateModule } from '@ngx-translate/core';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { APP_DIALOG_DEFAULTS } from '../../../core/dialog/app-dialog-defaults';
import { ToastrService } from 'ngx-toastr';
import { AIStudioService } from '../../../core/services/ai-studio.service';
import { TrainingJobResponse } from '../../../core/models';
import { TrainingCreateDialogComponent } from './training-create-dialog.component';

@Component({
  selector: 'app-training-list',
  standalone: true,
  imports: [
    RouterLink,
    TranslateModule,
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatProgressBarModule,
    MatTooltipModule,
    DatePipe,
  ],
  templateUrl: './training-list.component.html',
})
export class TrainingListComponent implements OnInit, OnDestroy {
  private studioService = inject(AIStudioService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private pollInterval: ReturnType<typeof setInterval> | null = null;

  jobs = signal<TrainingJobResponse[]>([]);
  displayedColumns = ['base_model', 'status', 'progress', 'metrics', 'created_at', 'actions'];

  ngOnInit(): void {
    this.loadJobs();
    this.pollInterval = setInterval(() => this.loadJobs(), 5000);
  }

  ngOnDestroy(): void {
    if (this.pollInterval) clearInterval(this.pollInterval);
  }

  loadJobs(): void {
    this.studioService.listTrainingJobs().subscribe({
      next: (data) => this.jobs.set(data),
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to load jobs', 'Error'),
    });
  }

  openCreateDialog(): void {
    this.dialog.open(TrainingCreateDialogComponent, { ...APP_DIALOG_DEFAULTS })
      .afterClosed().subscribe((result) => { if (result) this.loadJobs(); });
  }

  cancelJob(id: string): void {
    this.studioService.cancelTrainingJob(id).subscribe({
      next: () => { this.toastr.success('Job cancelled', 'Success'); this.loadJobs(); },
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to cancel', 'Error'),
    });
  }

  formatMetrics(metrics: Record<string, unknown> | null): string {
    if (!metrics) return '--';
    const mAP = metrics['mAP50'] as number;
    return mAP != null ? `mAP: ${(mAP * 100).toFixed(1)}%` : '--';
  }
}
