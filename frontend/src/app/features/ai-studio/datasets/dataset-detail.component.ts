/**
 * Phase 2.1 + 2.7 — Dataset Detail page.
 *
 * - Gallery view of all DatasetImage rows with quick "Annotate" CTA.
 * - Dataset health card showing total/labeled/unlabeled, train/val/test split,
 *   class distribution bar chart, and warnings (e.g., missing val split,
 *   class imbalance).
 * - Phase 3.8 hook: "Auto-label" button enqueues a YOLO inference pass on
 *   un-annotated images.
 */
import { CommonModule, DatePipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatChipsModule } from '@angular/material/chips';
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
import { combineLatest } from 'rxjs';

import { AIStudioService } from '../../../core/services/ai-studio.service';
import { AIModelService } from '../../../core/services/ai-model.service';
import {
  DatasetDetailResponse,
  DatasetStatsResponse,
  AIModelResponse,
} from '../../../core/models';
import { resolveApiMediaUrl } from '../../../core/utils/api-media-url';
import { ChartThemeService } from '../../../core/services/chart-theme.service';

@Component({
  selector: 'app-dataset-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    CommonModule,
    FormsModule,
    RouterLink,
    DatePipe,
    TranslateModule,
    NgxEchartsDirective,
    MatButtonModule,
    MatIconModule,
    MatTooltipModule,
    MatProgressBarModule,
    MatProgressSpinnerModule,
    MatCardModule,
    MatChipsModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
  ],
  templateUrl: './dataset-detail.component.html',
})
export class DatasetDetailComponent {
  private route = inject(ActivatedRoute);
  private studio = inject(AIStudioService);
  private modelSvc = inject(AIModelService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private chartTheme = inject(ChartThemeService);
  private dialog = inject(MatDialog);

  readonly id = signal<string>('');
  readonly dataset = signal<DatasetDetailResponse | null>(null);
  readonly stats = signal<DatasetStatsResponse | null>(null);
  readonly loading = signal<boolean>(true);

  readonly aiModels = signal<AIModelResponse[]>([]);
  readonly selectedModelId = signal<string>('');
  readonly autoLabelConf = signal<number>(0.35);
  readonly autoLabelBusy = signal<boolean>(false);

  readonly resolveMediaUrl = resolveApiMediaUrl;

  readonly classChartOptions = computed(() => {
    this.chartTheme.themeEpoch();
    const s = this.stats();
    if (!s) return null;
    const theme = this.chartTheme;
    return {
      tooltip: theme.tooltipAxis(),
      grid: { left: 50, right: 16, top: 24, bottom: 70 },
      xAxis: theme.xAxisCategory(s.class_distribution.map((c) => c.class_name)),
      yAxis: theme.yAxisValue(''),
      series: [
        {
          type: 'bar',
          data: s.class_distribution.map((c) => c.count),
          itemStyle: { color: theme.barGradient },
          barMaxWidth: 32,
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
    combineLatest([
      this.studio.getDataset(id),
      this.studio.getDatasetStats(id),
      this.modelSvc.listForCompany(),
    ]).subscribe({
      next: ([ds, stats, models]) => {
        this.dataset.set(ds);
        this.stats.set(stats);
        const yolo = (models ?? []).filter((m: AIModelResponse) =>
          (m.model_type ?? '').toLowerCase().startsWith('yolo'),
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
