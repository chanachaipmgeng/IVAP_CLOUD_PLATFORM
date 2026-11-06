import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { DatePipe, SlicePipe } from '@angular/common';
import { RouterLink } from '@angular/router';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { MatInputModule } from '@angular/material/input';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { ToastrService } from 'ngx-toastr';
import { AIStudioService } from '@app/core/services/ai-studio.service';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { DatasetResponse } from '@app/core/models';
// Dataset/training dialogs are dynamically imported at their open sites so they
// don't weigh down the dataset-list page chunk (only types stay at compile time).
import type { TrainingCreateDialogData } from '@app/features/ai-studio/training/training-create-dialog.component';
import { ConfirmDialogComponent, ConfirmDialogData } from '@app/shared/components/confirm-dialog/confirm-dialog.component';
import { SkeletonLoaderComponent } from '@app/shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '@app/shared/components/empty-state/empty-state.component';
import { StatisticsCardComponent } from '@app/shared/components/statistics-card/statistics-card.component';
import { KpiGridComponent } from '@app/shared/components/kpi-grid/kpi-grid.component';
import { AppBadgeComponent, BadgeStatus } from '@app/shared/components/app-badge/app-badge.component';
import { ViewToggleComponent } from '@app/shared/components/view-toggle/view-toggle.component';
import { IVAP_VIEW_CARDS_TABLE_DATASET } from '@app/shared/components/view-toggle/view-toggle.presets';
import { allowDatasetFileDrop } from '@app/core/utils/dataset-file-drop';
import {
  DatasetDropUploadError,
  uploadFilesToDataset,
} from './dataset-drop-upload';
import { AiStudioSectionHeaderComponent } from '@app/features/ai-studio/ai-studio-section-header.component';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { MatFormFieldModule } from '@angular/material/form-field';
import { IVAP_FIELD_WIDTH_FILTER_SEARCH_MAX_MD } from '@app/shared/components/ivap-form-field/ivap-form-field.constants';

export type DatasetStatusFilter = 'all' | 'ready' | 'uploading' | 'other';

@Component({
  selector: 'app-dataset-list',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    RouterLink,
    TranslateModule,
    MatTableModule,
    MatButtonModule,
    MatIconModule,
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
  templateUrl: './dataset-list.component.html',
  styleUrl: './dataset-list.component.scss',
})
export class DatasetListComponent implements OnInit {
  readonly viewToggleOptions = IVAP_VIEW_CARDS_TABLE_DATASET;
  readonly fieldWidthSearchMaxMd = IVAP_FIELD_WIDTH_FILTER_SEARCH_MAX_MD;

  private studioService = inject(AIStudioService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  datasets = signal<DatasetResponse[]>([]);
  loading = signal(true);
  loadError = signal(false);
  searchQuery = signal('');
  statusFilter = signal<DatasetStatusFilter>('all');
  categoryFilter = signal<string>('all');
  viewMode = signal<'cards' | 'table'>('cards');

  setViewMode(mode: string): void {
    this.viewMode.set(mode as 'cards' | 'table');
  }

  dropHighlightId = signal<string | null>(null);
  uploadingDatasetId = signal<string | null>(null);

  displayedColumns = [
    'name',
    'category',
    'images',
    'training',
    'status',
    'updated',
    'actions',
  ];

  readonly stats = computed(() => {
    const list = this.datasets();
    return {
      total: list.length,
      images: list.reduce((sum, d) => sum + (d.image_count ?? 0), 0),
      ready: list.filter((d) => d.status === 'ready').length,
      trainingActive: list.reduce((sum, d) => sum + (d.active_training_jobs_count ?? 0), 0),
    };
  });

  readonly categories = computed(() => {
    const set = new Set<string>();
    for (const d of this.datasets()) {
      const c = d.category?.trim();
      if (c) set.add(c);
    }
    return [...set].sort((a, b) => a.localeCompare(b));
  });

  readonly hasActiveTraining = computed(() => this.stats().trainingActive > 0);

  readonly filteredDatasets = computed(() => {
    const q = this.searchQuery().trim().toLowerCase();
    const status = this.statusFilter();
    const cat = this.categoryFilter();
    return this.datasets().filter((row) => {
      if (status === 'ready' && row.status !== 'ready') return false;
      if (status === 'uploading' && row.status !== 'uploading') return false;
      if (status === 'other' && (row.status === 'ready' || row.status === 'uploading')) return false;
      if (cat !== 'all' && (row.category ?? '') !== cat) return false;
      if (!q) return true;
      const hay = [
        row.name,
        row.description ?? '',
        row.category ?? '',
        row.status,
        row.latest_version_label ?? '',
      ]
        .join(' ')
        .toLowerCase();
      return hay.includes(q);
    });
  });

  ngOnInit(): void {
    this.loadDatasets();
  }

  loadDatasets(): void {
    this.loading.set(true);
    this.loadError.set(false);
    this.studioService.listDatasets().subscribe({
      next: (data) => {
        this.datasets.set(data);
        this.loading.set(false);
        this.loadError.set(false);
      },
      error: (err) => {
        this.loading.set(false);
        this.loadError.set(true);
        this.toastr.error(
          err.error?.detail || this.translate.instant('TOAST.ERROR'),
          this.translate.instant('TOAST.ERROR'),
        );
      },
    });
  }

  onSearchInput(event: Event): void {
    this.searchQuery.set((event.target as HTMLInputElement).value);
  }

  statusBadge(status: string): { badge: BadgeStatus; key: string } {
    switch (status) {
      case 'ready':
        return { badge: 'success', key: 'AI_STUDIO.DATASET_STATUS_ready' };
      case 'uploading':
        return { badge: 'warning', key: 'AI_STUDIO.DATASET_STATUS_uploading' };
      default:
        return { badge: 'offline', key: 'AI_STUDIO.DATASET_STATUS_other' };
    }
  }

  canTrain(row: DatasetResponse): boolean {
    return row.status === 'ready' && row.image_count > 0 && (row.active_training_jobs_count ?? 0) === 0;
  }

  trainingSummary(row: DatasetResponse): string {
    const total = row.training_jobs_count ?? 0;
    const active = row.active_training_jobs_count ?? 0;
    const done = row.completed_training_jobs_count ?? 0;
    if (active > 0) {
      return this.translate.instant('AI_STUDIO.DATASET_TRAINING_ACTIVE', { active, total });
    }
    if (total === 0) {
      return this.translate.instant('AI_STUDIO.DATASET_TRAINING_NONE');
    }
    return this.translate.instant('AI_STUDIO.DATASET_TRAINING_DONE', { done, total });
  }

  async openCreateDialog(): Promise<void> {
    const { DatasetCreateDialogComponent } = await import('./dataset-create-dialog.component');
    this.dialog
      .open(DatasetCreateDialogComponent, { ...APP_M3_DIALOG_DEFAULTS })
      .afterClosed()
      .subscribe((result) => {
        if (result) this.loadDatasets();
      });
  }

  onDatasetDragOver(event: DragEvent, row: DatasetResponse): void {
    if (this.uploadingDatasetId()) return;
    allowDatasetFileDrop(event);
    this.dropHighlightId.set(row.id);
  }

  onDatasetDragLeave(event: DragEvent, row: DatasetResponse): void {
    event.preventDefault();
    const related = event.relatedTarget as Node | null;
    const current = event.currentTarget as HTMLElement;
    if (related && current.contains(related)) return;
    if (this.dropHighlightId() === row.id) {
      this.dropHighlightId.set(null);
    }
  }

  onDatasetDrop(event: DragEvent, row: DatasetResponse): void {
    allowDatasetFileDrop(event);
    this.dropHighlightId.set(null);
    const files = event.dataTransfer?.files;
    if (!files?.length || this.uploadingDatasetId()) return;
    this.uploadDroppedFiles(row, files);
  }

  uploadDroppedFiles(dataset: DatasetResponse, fileList: FileList): void {
    this.uploadingDatasetId.set(dataset.id);
    uploadFilesToDataset(this.studioService, dataset.id, fileList).subscribe({
      next: (res) => {
        if (res.kind === 'zip') {
          this.toastr.success(
            this.translate.instant('AI_STUDIO.TOAST_ZIP_OK', {
              files: res.extracted_files,
              images: res.image_count,
            }),
          );
        } else {
          this.toastr.success(
            this.translate.instant('AI_STUDIO.IMG_TOAST_OK', { count: res.uploaded }),
          );
        }
        this.uploadingDatasetId.set(null);
        this.loadDatasets();
      },
      error: (err) => {
        this.uploadingDatasetId.set(null);
        if (err instanceof DatasetDropUploadError) {
          if (err.code === 'invalid') {
            this.toastr.warning(this.translate.instant('AI_STUDIO.DATASET_DROP_INVALID'));
          } else {
            this.toastr.warning(
              this.translate.instant('AI_STUDIO.ZIP_TOO_LARGE', { max: err.message }),
            );
          }
          return;
        }
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  async openUploadDialog(dataset: DatasetResponse): Promise<void> {
    const { DatasetUploadDialogComponent } = await import('./dataset-upload-dialog.component');
    this.dialog
      .open(DatasetUploadDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data: dataset })
      .afterClosed()
      .subscribe((result) => {
        if (result) this.loadDatasets();
      });
  }

  async openZipUploadDialog(dataset: DatasetResponse): Promise<void> {
    const { DatasetZipUploadDialogComponent } = await import('./dataset-zip-upload-dialog.component');
    this.dialog
      .open(DatasetZipUploadDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data: dataset })
      .afterClosed()
      .subscribe((result) => {
        if (result) this.loadDatasets();
      });
  }

  async openTrainingDialog(dataset: DatasetResponse): Promise<void> {
    const data: TrainingCreateDialogData = { datasetId: dataset.id };
    const { TrainingCreateDialogComponent } = await import('@app/features/ai-studio/training/training-create-dialog.component');
    this.dialog
      .open(TrainingCreateDialogComponent, {
        ...APP_M3_DIALOG_DEFAULTS,
        data,
        minWidth: 'min(480px, 96vw)',
      })
      .afterClosed()
      .subscribe((result) => {
        if (result) this.loadDatasets();
      });
  }

  deleteDataset(id: string, name?: string): void {
    const dialogData: ConfirmDialogData = {
      title: this.translate.instant('DATASETS.DELETE_TITLE'),
      message: this.translate.instant('DATASETS.DELETE_MESSAGE', { name: name ?? '' }),
      icon: 'delete_forever',
      color: 'warn',
      confirmKey: 'COMMON.DELETE',
      cancelKey: 'COMMON.CANCEL',
    };
    this.dialog
      .open(ConfirmDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data: dialogData })
      .afterClosed()
      .subscribe((ok) => {
        if (!ok) return;
        this.studioService.deleteDataset(id).subscribe({
          next: () => {
            this.toastr.success(
              this.translate.instant('TOAST.DATASET_DELETED'),
              this.translate.instant('TOAST.SUCCESS'),
            );
            this.loadDatasets();
          },
          error: (err) =>
            this.toastr.error(
              err.error?.detail || this.translate.instant('TOAST.DATASET_DELETE_FAIL'),
              this.translate.instant('TOAST.ERROR'),
            ),
        });
      });
  }
}
