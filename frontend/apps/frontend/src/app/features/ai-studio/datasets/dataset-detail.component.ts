/**
 * Dataset detail — health stats, versions, training context, gallery, auto-label.
 */
import { DatePipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatDialog } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatSelectModule } from '@angular/material/select';
import { MatTooltipModule } from '@angular/material/tooltip';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { NgxEchartsDirective } from 'ngx-echarts';
import { ToastrService } from 'ngx-toastr';
import { forkJoin } from 'rxjs';

import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { AIStudioService } from '@app/core/services/ai-studio.service';
import { AIModelService } from '@app/core/services/ai-model.service';
import {
  DatasetDetailResponse,
  DatasetStatsResponse,
  DatasetVersionResponse,
  AIModelResponse,
  TrainingJobResponse,
} from '@app/core/models';
import { ChartThemeService } from '@app/core/services/chart-theme.service';
import { AppBadgeComponent, BadgeStatus } from '@app/shared/components/app-badge/app-badge.component';
import { StatisticsCardComponent } from '@app/shared/components/statistics-card/statistics-card.component';
import { KpiGridComponent } from '@app/shared/components/kpi-grid/kpi-grid.component';
import { SkeletonLoaderComponent } from '@app/shared/components/skeleton-loader/skeleton-loader.component';
import { ConfirmDialogComponent, ConfirmDialogData } from '@app/shared/components/confirm-dialog/confirm-dialog.component';
import { DatasetUploadDialogComponent } from './dataset-upload-dialog.component';
import { DatasetZipUploadDialogComponent } from './dataset-zip-upload-dialog.component';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import {
  TrainingCreateDialogComponent,
  TrainingCreateDialogData,
} from '@app/features/ai-studio/training/training-create-dialog.component';
import { FileDropZoneDirective } from '@app/shared/directives/file-drop-zone.directive';
import {
  DatasetDropUploadError,
  uploadFilesToDataset,
} from './dataset-drop-upload';

export type GalleryFilter = 'all' | 'labeled' | 'unlabeled';

@Component({
  selector: 'app-dataset-detail',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    RouterLink,
    FormsModule,
    DatePipe,
    TranslateModule,
    NgxEchartsDirective,
    MatButtonModule,
    MatIconModule,
    MatTooltipModule,
    MatProgressBarModule,
    MatProgressSpinnerModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonToggleModule,
    AppBadgeComponent,
    StatisticsCardComponent,
    KpiGridComponent,
    SkeletonLoaderComponent,
    FileDropZoneDirective,
    IvapFormFieldDirective,
  ],
  templateUrl: './dataset-detail.component.html',
  styleUrl: './dataset-detail.component.scss',
})
export class DatasetDetailComponent {
  private route = inject(ActivatedRoute);
  private studio = inject(AIStudioService);
  private modelSvc = inject(AIModelService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private chartTheme = inject(ChartThemeService);
  private dialog = inject(MatDialog);

  readonly id = signal('');
  readonly dataset = signal<DatasetDetailResponse | null>(null);
  readonly stats = signal<DatasetStatsResponse | null>(null);
  readonly versions = signal<DatasetVersionResponse[]>([]);
  readonly trainingJobs = signal<TrainingJobResponse[]>([]);
  readonly loading = signal(true);
  readonly snapshotting = signal(false);
  readonly restoringId = signal<string | null>(null);
  readonly previewUrls = signal<Record<string, string>>({});

  readonly aiModels = signal<AIModelResponse[]>([]);
  readonly selectedModelId = signal('');
  readonly autoLabelConf = signal(0.35);
  readonly autoLabelBusy = signal(false);

  readonly galleryFilter = signal<GalleryFilter>('all');
  readonly gallerySearch = signal('');
  readonly dropUploading = signal(false);

  readonly labelPercent = computed(() => {
    const s = this.stats();
    if (!s || s.total_images <= 0) return 0;
    return Math.round((s.labeled_images / s.total_images) * 100);
  });

  readonly filteredImages = computed(() => {
    const ds = this.dataset();
    if (!ds?.images) return [];
    const q = this.gallerySearch().trim().toLowerCase();
    const f = this.galleryFilter();
    return ds.images.filter((img, idx) => {
      const labeled = !!img.annotations;
      if (f === 'labeled' && !labeled) return false;
      if (f === 'unlabeled' && labeled) return false;
      if (!q) return true;
      const hay = [img.label ?? '', img.file_path, String(idx + 1)].join(' ').toLowerCase();
      return hay.includes(q);
    });
  });

  readonly recentTrainingJobs = computed(() =>
    this.trainingJobs()
      .filter((j) => j.dataset_id === this.id())
      .slice(0, 5),
  );

  readonly classChartOptions = computed(() => {
    this.chartTheme.themeEpoch();
    const s = this.stats();
    if (!s?.class_distribution.length) return null;
    const theme = this.chartTheme;
    return {
      tooltip: theme.tooltipAxis(),
      grid: { left: 48, right: 16, top: 24, bottom: 72 },
      xAxis: theme.xAxisCategory(s.class_distribution.map((c) => c.class_name)),
      yAxis: theme.yAxisValue(''),
      series: [
        {
          type: 'bar',
          data: s.class_distribution.map((c) => c.count),
          itemStyle: { color: theme.barGradient },
          barMaxWidth: 36,
        },
      ],
    };
  });

  readonly splitChartOptions = computed(() => {
    this.chartTheme.themeEpoch();
    const s = this.stats();
    if (!s) return null;
    const total = s.train_count + s.val_count + s.test_count;
    if (total <= 0) return null;
    const theme = this.chartTheme;
    return {
      tooltip: { trigger: 'item' as const },
      legend: {
        bottom: 0,
        textStyle: { color: theme.axisLabel },
      },
      series: [
        {
          type: 'pie',
          radius: ['42%', '68%'],
          center: ['50%', '45%'],
          data: [
            { name: 'train', value: s.train_count, itemStyle: { color: this.chartTheme.seriesCyan } },
            { name: 'val', value: s.val_count, itemStyle: { color: this.chartTheme.textMuted } },
            { name: 'test', value: s.test_count, itemStyle: { color: this.chartTheme.accentGreen } },
          ].filter((d) => d.value > 0),
          label: { color: theme.axisLabel, fontSize: 11 },
        },
      ],
    };
  });

  constructor() {
    this.route.paramMap.subscribe((pm) => {
      this.id.set(pm.get('id') ?? '');
      this.load();
    });
  }

  private load(): void {
    const id = this.id();
    if (!id) return;
    this.loading.set(true);
    forkJoin({
      ds: this.studio.getDataset(id),
      stats: this.studio.getDatasetStats(id),
      models: this.modelSvc.listForCompany(),
      versions: this.studio.listDatasetVersions(id),
      jobs: this.studio.listTrainingJobs(),
    }).subscribe({
      next: ({ ds, stats, models, versions, jobs }) => {
        this.dataset.set(ds);
        this.loadPreviews(ds.images ?? []);
        this.stats.set(stats);
        this.versions.set(versions ?? []);
        this.trainingJobs.set(jobs ?? []);
        const yolo = (models ?? []).filter((m: AIModelResponse) =>
          (m.model_type ?? '').toLowerCase().includes('yolo'),
        );
        this.aiModels.set(yolo);
        if (yolo.length && !this.selectedModelId()) {
          this.selectedModelId.set(yolo[0].id);
        }
        this.loading.set(false);
      },
      error: (err) => {
        this.loading.set(false);
        this.toastr.error(err?.error?.detail ?? this.translate.instant('TOAST.ERROR'));
      },
    });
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

  canTrain(): boolean {
    const d = this.dataset();
    return (
      !!d &&
      d.status === 'ready' &&
      d.image_count > 0 &&
      (d.active_training_jobs_count ?? 0) === 0
    );
  }

  imageIndex(imgId: string): number {
    const imgs = this.dataset()?.images ?? [];
    return imgs.findIndex((i) => i.id === imgId);
  }

  onGallerySearch(event: Event): void {
    this.gallerySearch.set((event.target as HTMLInputElement).value);
  }

  onDetailFilesDropped(fileList: File[]): void {
    const id = this.id();
    if (!id || fileList.length === 0) return;
    this.dropUploading.set(true);
    uploadFilesToDataset(this.studio, id, fileList).subscribe({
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
        this.dropUploading.set(false);
        this.load();
      },
      error: (err) => {
        this.dropUploading.set(false);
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
        this.toastr.error(err?.error?.detail ?? this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  openUploadDialog(): void {
    const ds = this.dataset();
    if (!ds) return;
    this.dialog
      .open(DatasetUploadDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data: ds })
      .afterClosed()
      .subscribe((ok) => {
        if (ok) this.load();
      });
  }

  openZipDialog(): void {
    const ds = this.dataset();
    if (!ds) return;
    this.dialog
      .open(DatasetZipUploadDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data: ds })
      .afterClosed()
      .subscribe((ok) => {
        if (ok) this.load();
      });
  }

  private loadPreviews(images: { id: string }[]): void {
    for (const url of Object.values(this.previewUrls())) {
      URL.revokeObjectURL(url);
    }
    this.previewUrls.set({});
    for (const img of images) {
      this.studio.getDatasetImageFile(img.id).subscribe({
        next: (blob) => {
          const url = URL.createObjectURL(blob);
          this.previewUrls.update((current) => ({ ...current, [img.id]: url }));
        },
      });
    }
  }

  createSnapshot(): void {
    const id = this.id();
    if (!id || this.snapshotting()) return;
    this.snapshotting.set(true);
    this.studio.createDatasetVersion(id).subscribe({
      next: () => {
        this.snapshotting.set(false);
        this.toastr.success(this.translate.instant('AI_STUDIO.DATASET_DETAIL_SNAPSHOT_OK'));
        this.load();
      },
      error: (err: { error?: { detail?: string } }) => {
        this.snapshotting.set(false);
        this.toastr.error(err?.error?.detail ?? this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  restoreVersion(version: DatasetVersionResponse): void {
    const id = this.id();
    if (!id || this.restoringId()) return;
    const dialogData: ConfirmDialogData = {
      title: this.translate.instant('AI_STUDIO.DATASET_DETAIL_RESTORE_TITLE'),
      message: this.translate.instant('AI_STUDIO.DATASET_DETAIL_RESTORE_MESSAGE', {
        label: version.version_label,
      }),
      icon: 'history',
      color: 'warn',
      confirmKey: 'AI_STUDIO.DATASET_DETAIL_RESTORE',
      cancelKey: 'COMMON.CANCEL',
    };
    this.dialog
      .open(ConfirmDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data: dialogData })
      .afterClosed()
      .subscribe((ok) => {
        if (!ok) return;
        this.restoringId.set(version.id);
        this.studio.restoreDatasetVersion(id, version.id).subscribe({
          next: () => {
            this.restoringId.set(null);
            this.toastr.success(this.translate.instant('AI_STUDIO.DATASET_DETAIL_RESTORE_OK'));
            this.load();
          },
          error: (err: { error?: { detail?: string } }) => {
            this.restoringId.set(null);
            this.toastr.error(err?.error?.detail ?? this.translate.instant('TOAST.ERROR'));
          },
        });
      });
  }

  openTrainingDialog(): void {
    const data: TrainingCreateDialogData = { datasetId: this.id() };
    this.dialog
      .open(TrainingCreateDialogComponent, {
        ...APP_M3_DIALOG_DEFAULTS,
        data,
        minWidth: 'min(480px, 96vw)',
      })
      .afterClosed()
      .subscribe((ok) => {
        if (ok) this.load();
      });
  }

  deleteDataset(): void {
    const ds = this.dataset();
    if (!ds) return;
    const dialogData: ConfirmDialogData = {
      title: this.translate.instant('DATASETS.DELETE_TITLE'),
      message: this.translate.instant('DATASETS.DELETE_MESSAGE', { name: ds.name }),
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
        this.studio.deleteDataset(ds.id).subscribe({
          next: () => {
            this.toastr.success(
              this.translate.instant('TOAST.DATASET_DELETED'),
              this.translate.instant('TOAST.SUCCESS'),
            );
            window.history.back();
          },
          error: (err) =>
            this.toastr.error(
              err?.error?.detail ?? this.translate.instant('TOAST.ERROR'),
            ),
        });
      });
  }

  queueAutoLabel(): void {
    const ds = this.dataset();
    const mid = this.selectedModelId();
    if (!ds || !mid) return;
    this.autoLabelBusy.set(true);
    this.studio.queueAutoLabel(ds.id, mid, this.autoLabelConf()).subscribe({
      next: (resp) => {
        this.autoLabelBusy.set(false);
        this.toastr.success(
          this.translate.instant('AI_STUDIO.AUTOLABEL_QUEUED', { count: resp.queued }),
        );
      },
      error: (err) => {
        this.autoLabelBusy.set(false);
        this.toastr.error(err?.error?.detail ?? this.translate.instant('TOAST.ERROR'));
      },
    });
  }
}
