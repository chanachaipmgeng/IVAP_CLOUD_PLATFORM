import { Component, inject, OnInit, signal, OnDestroy } from '@angular/core';
import { DatePipe, SlicePipe } from '@angular/common';
import { RouterLink } from '@angular/router';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { APP_DIALOG_DEFAULTS } from '../../../core/dialog/app-dialog-defaults';
import { ToastrService } from 'ngx-toastr';
import { forkJoin } from 'rxjs';
import { AIStudioService } from '../../../core/services/ai-studio.service';
import { TrainingJobResponse } from '../../../core/models';
import { TrainingCreateDialogComponent } from './training-create-dialog.component';
import { SkeletonLoaderComponent } from '../../../shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '../../../shared/components/empty-state/empty-state.component';
import { formatTrainingMetricsShort } from '../../../core/utils/training-metrics';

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
    SlicePipe,
    SkeletonLoaderComponent,
    EmptyStateComponent,
  ],
  templateUrl: './training-list.component.html',
})
export class TrainingListComponent implements OnInit, OnDestroy {
  private studioService = inject(AIStudioService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private pollInterval: ReturnType<typeof setInterval> | null = null;

  jobs = signal<TrainingJobResponse[]>([]);
  /** Fallback map when API omits ``dataset_name`` (legacy rows). */
  private datasetNameById = signal<Record<string, string>>({});
  loadingInitial = signal(true);
  displayedColumns = ['base_model', 'dataset', 'status', 'progress', 'metrics', 'created_at', 'actions'];

  ngOnInit(): void {
    this.loadJobs(true);
    this.pollInterval = setInterval(() => this.loadJobs(false), 5000);
  }

  ngOnDestroy(): void {
    if (this.pollInterval) clearInterval(this.pollInterval);
  }

  loadJobs(showLoading = false): void {
    if (showLoading) this.loadingInitial.set(true);
    forkJoin({
      jobs: this.studioService.listTrainingJobs(),
      datasets: this.studioService.listDatasets(),
    }).subscribe({
      next: ({ jobs, datasets }) => {
        const nameMap: Record<string, string> = {};
        for (const d of datasets) {
          nameMap[d.id] = d.name;
        }
        this.datasetNameById.set(nameMap);
        this.jobs.set(jobs);
        this.loadingInitial.set(false);
      },
      error: (err: { error?: { detail?: string } }) => {
        this.loadingInitial.set(false);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  /** Human-readable dataset label for table + tooltips. */
  datasetLabel(row: TrainingJobResponse): string {
    const fromApi = row.dataset_name?.trim();
    if (fromApi) return fromApi;
    if (row.dataset_id) {
      const fromList = this.datasetNameById()[row.dataset_id];
      if (fromList) return fromList;
      return row.dataset_id.slice(0, 8) + '…';
    }
    return this.translate.instant('AI_STUDIO.DATASET_REMOVED');
  }

  openCreateDialog(): void {
    this.dialog.open(TrainingCreateDialogComponent, { ...APP_DIALOG_DEFAULTS })
      .afterClosed().subscribe((result) => { if (result) this.loadJobs(); });
  }

  cancelJob(id: string): void {
    this.studioService.cancelTrainingJob(id).subscribe({
      next: () => { this.toastr.success(this.translate.instant('TOAST.TRAINING_CANCELLED'), this.translate.instant('TOAST.SUCCESS')); this.loadJobs(); },
      error: (err: any) => this.toastr.error(err.error?.detail || this.translate.instant('TOAST.TRAINING_CANCEL_FAIL'), this.translate.instant('TOAST.ERROR')),
    });
  }

  formatMetrics(metrics: Record<string, unknown> | null): string {
    return formatTrainingMetricsShort(metrics);
  }
}
