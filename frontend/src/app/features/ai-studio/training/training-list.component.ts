import { Component, computed, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { DatePipe, SlicePipe } from '@angular/common';
import { RouterLink } from '@angular/router';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { MatInputModule } from '@angular/material/input';
import { IvapFormFieldDirective } from '../../../shared/components/ivap-form-field/ivap-form-field.directive';
import { MatFormFieldModule } from '@angular/material/form-field';
import { IVAP_FIELD_WIDTH_FILTER_SEARCH_MAX_MD } from '../../../shared/components/ivap-form-field/ivap-form-field.constants';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { APP_M3_DIALOG_DEFAULTS } from '../../../core/dialog/app-dialog-defaults';
import { ToastrService } from 'ngx-toastr';
import { forkJoin } from 'rxjs';
import { AIStudioService } from '../../../core/services/ai-studio.service';
import { TrainingJobResponse } from '../../../core/models';
// Dynamically imported in openCreateDialog() — keeps it out of the training-list chunk.
import {
  TrainingDeleteDialogComponent,
  TrainingDeleteDialogData,
  TrainingDeleteDialogResult,
} from './training-delete-dialog.component';
import { SkeletonLoaderComponent } from '../../../shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '../../../shared/components/empty-state/empty-state.component';
import { StatisticsCardComponent } from '../../../shared/components/statistics-card/statistics-card.component';
import { KpiGridComponent } from '../../../shared/components/kpi-grid/kpi-grid.component';
import { AppBadgeComponent, BadgeStatus } from '../../../shared/components/app-badge/app-badge.component';
import { ViewToggleComponent } from '../../../shared/components/view-toggle/view-toggle.component';
import { IVAP_VIEW_CARDS_TABLE_TRAINING } from '../../../shared/components/view-toggle/view-toggle.presets';
import {
  extractTrainingScalars,
  formatMetricPercent,
  formatTrainingMetricsShort,
  hasTrainingScalars,
} from '../../../core/utils/training-metrics';
import { AiStudioSectionHeaderComponent } from '../ai-studio-section-header.component';

export type TrainingStatusFilter = 'all' | 'running' | 'queued' | 'completed' | 'failed' | 'cancelled';

@Component({
  selector: 'app-training-list',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    RouterLink,
    TranslateModule,
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatProgressBarModule,
    MatTooltipModule,
    MatInputModule,
    MatFormFieldModule,
    IvapFormFieldDirective,
    MatButtonToggleModule,
    DatePipe,
    SlicePipe,
    SkeletonLoaderComponent,
    EmptyStateComponent,
    StatisticsCardComponent,
    KpiGridComponent,
    AppBadgeComponent,
    ViewToggleComponent,
    AiStudioSectionHeaderComponent,
  ],
  templateUrl: './training-list.component.html',
  styleUrl: './training-list.component.scss',
})
export class TrainingListComponent implements OnInit, OnDestroy {
  readonly viewToggleOptions = IVAP_VIEW_CARDS_TABLE_TRAINING;
  readonly fieldWidthSearchMaxMd = IVAP_FIELD_WIDTH_FILTER_SEARCH_MAX_MD;

  private studioService = inject(AIStudioService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private pollInterval: ReturnType<typeof setInterval> | null = null;

  jobs = signal<TrainingJobResponse[]>([]);
  private datasetNameById = signal<Record<string, string>>({});
  loadingInitial = signal(true);
  searchQuery = signal('');
  statusFilter = signal<TrainingStatusFilter>('all');
  viewMode = signal<'cards' | 'table'>('cards');

  setViewMode(mode: string): void {
    this.viewMode.set(mode as 'cards' | 'table');
  }

  resumeBusyId = signal<string | null>(null);
  deleteBusyId = signal<string | null>(null);

  displayedColumns = [
    'base_model',
    'dataset',
    'status',
    'progress',
    'metrics',
    'timing',
    'actions',
  ];

  readonly stats = computed(() => {
    const list = this.jobs();
    return {
      total: list.length,
      running: list.filter((j) => j.status === 'running').length,
      queued: list.filter((j) => j.status === 'queued').length,
      completed: list.filter((j) => j.status === 'completed').length,
      failed: list.filter((j) => j.status === 'failed').length,
    };
  });

  readonly filteredJobs = computed(() => {
    const q = this.searchQuery().trim().toLowerCase();
    const filter = this.statusFilter();
    return this.jobs().filter((row) => {
      if (filter !== 'all' && row.status !== filter) return false;
      if (!q) return true;
      const dataset = this.datasetLabel(row).toLowerCase();
      const hay = [
        row.base_model,
        row.id,
        dataset,
        row.dataset_version_label ?? '',
        row.status,
        row.error_message ?? '',
      ]
        .join(' ')
        .toLowerCase();
      return hay.includes(q);
    });
  });

  readonly hasActiveJobs = computed(() =>
    this.jobs().some((j) => j.status === 'running' || j.status === 'queued'),
  );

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
        this.toastr.error(
          err.error?.detail || this.translate.instant('TOAST.ERROR'),
          this.translate.instant('TOAST.ERROR'),
        );
      },
    });
  }

  onSearchInput(event: Event): void {
    const value = (event.target as HTMLInputElement).value ?? '';
    this.searchQuery.set(value);
  }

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

  configNumber(row: TrainingJobResponse, key: string): number | null {
    const cfg = row.config;
    if (!cfg || typeof cfg !== 'object') return null;
    const raw = cfg[key];
    if (typeof raw === 'number' && Number.isFinite(raw)) return raw;
    return null;
  }

  epochsLabel(row: TrainingJobResponse): string {
    const total = this.configNumber(row, 'epochs') ?? 50;
    const done = Math.round((row.progress / 100) * total);
    if (row.status === 'running' || row.status === 'queued') {
      return `${Math.min(done, total)} / ${total}`;
    }
    return String(total);
  }

  trainingParamsChips(row: TrainingJobResponse): string[] {
    const chips: string[] = [];
    const epochs = this.configNumber(row, 'epochs');
    const batch = this.configNumber(row, 'batch') ?? this.configNumber(row, 'batch_size');
    const imgsz = this.configNumber(row, 'imgsz');
    if (epochs != null) chips.push(`epochs ${epochs}`);
    if (batch != null) chips.push(`batch ${batch}`);
    if (imgsz != null) chips.push(`${imgsz}px`);
    const device = row.config?.['device'];
    if (typeof device === 'string' && device.trim()) chips.push(device.trim());
    return chips;
  }

  durationLabel(row: TrainingJobResponse): string {
    const start = row.started_at ?? row.created_at;
    if (!start) return '—';
    const endMs = row.completed_at
      ? new Date(row.completed_at).getTime()
      : row.status === 'running'
        ? Date.now()
        : null;
    if (endMs == null) return '—';
    const sec = Math.max(0, Math.floor((endMs - new Date(start).getTime()) / 1000));
    if (sec < 60) return `${sec}s`;
    if (sec < 3600) return `${Math.floor(sec / 60)}m`;
    const h = Math.floor(sec / 3600);
    const m = Math.floor((sec % 3600) / 60);
    return m > 0 ? `${h}h ${m}m` : `${h}h`;
  }

  statusBadge(status: string): BadgeStatus {
    switch (status) {
      case 'running':
        return 'live';
      case 'completed':
        return 'success';
      case 'failed':
        return 'error';
      case 'queued':
        return 'info';
      case 'cancelled':
        return 'offline';
      default:
        return 'warning';
    }
  }

  statusLabel(status: string): string {
    const key = `AI_STUDIO.TRAINING_STATUS_${status}`;
    const translated = this.translate.instant(key);
    return translated !== key ? translated : status;
  }

  async openCreateDialog(): Promise<void> {
    const { TrainingCreateDialogComponent } = await import('./training-create-dialog.component');
    this.dialog
      .open(TrainingCreateDialogComponent, { ...APP_M3_DIALOG_DEFAULTS })
      .afterClosed()
      .subscribe((result) => {
        if (result) this.loadJobs();
      });
  }

  canDeleteJob(row: TrainingJobResponse): boolean {
    return row.status === 'completed' || row.status === 'failed';
  }

  deleteJob(row: TrainingJobResponse, event?: Event): void {
    event?.stopPropagation();
    event?.preventDefault();
    if (!this.canDeleteJob(row)) return;

    const label = `${row.base_model} · ${row.id.slice(0, 8)}…`;
    const data: TrainingDeleteDialogData = {
      jobLabel: label,
      hasWeights: !!row.result_model_path?.trim(),
    };

    this.dialog
      .open(TrainingDeleteDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data })
      .afterClosed()
      .subscribe((result: TrainingDeleteDialogResult | undefined) => {
        if (!result) return;
        this.deleteBusyId.set(row.id);
        this.studioService
          .deleteTrainingJob(row.id, {
            deleteArtifacts: result.deleteArtifacts,
            deleteWeights: result.deleteWeights,
          })
          .subscribe({
            next: () => {
              this.deleteBusyId.set(null);
              this.toastr.success(
                this.translate.instant('TOAST.TRAINING_DELETED'),
                this.translate.instant('TOAST.SUCCESS'),
              );
              this.loadJobs();
            },
            error: (err: { error?: { detail?: string } }) => {
              this.deleteBusyId.set(null);
              this.toastr.error(
                err.error?.detail || this.translate.instant('TOAST.TRAINING_DELETE_FAIL'),
                this.translate.instant('TOAST.ERROR'),
              );
            },
          });
      });
  }

  cancelJob(id: string, event?: Event): void {
    event?.stopPropagation();
    event?.preventDefault();
    this.studioService.cancelTrainingJob(id).subscribe({
      next: () => {
        this.toastr.success(
          this.translate.instant('TOAST.TRAINING_CANCELLED'),
          this.translate.instant('TOAST.SUCCESS'),
        );
        this.loadJobs();
      },
      error: (err: { error?: { detail?: string } }) =>
        this.toastr.error(
          err.error?.detail || this.translate.instant('TOAST.TRAINING_CANCEL_FAIL'),
          this.translate.instant('TOAST.ERROR'),
        ),
    });
  }

  resumeJob(row: TrainingJobResponse, event?: Event): void {
    event?.stopPropagation();
    event?.preventDefault();
    if (!row.resume_available) return;
    this.resumeBusyId.set(row.id);
    this.studioService.resumeTrainingJob(row.id).subscribe({
      next: () => {
        this.resumeBusyId.set(null);
        this.toastr.success(this.translate.instant('AI_STUDIO.RESUME_OK'));
        this.loadJobs();
      },
      error: (err: { error?: { detail?: string } }) => {
        this.resumeBusyId.set(null);
        this.toastr.error(err.error?.detail ?? this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  formatMetrics(metrics: Record<string, unknown> | null): string {
    return formatTrainingMetricsShort(metrics);
  }

  hasMetrics(metrics: Record<string, unknown> | null): boolean {
    return hasTrainingScalars(metrics);
  }

  metricChips(metrics: Record<string, unknown> | null): { label: string; value: string }[] {
    const s = extractTrainingScalars(metrics);
    const chips: { label: string; value: string }[] = [];
    if (s.map50 != null) {
      chips.push({
        label: this.translate.instant('AI_STUDIO.METRIC_MAP50'),
        value: formatMetricPercent(s.map50),
      });
    }
    if (s.map50_95 != null) {
      chips.push({
        label: this.translate.instant('AI_STUDIO.METRIC_MAP50_95'),
        value: formatMetricPercent(s.map50_95),
      });
    }
    return chips;
  }
}
