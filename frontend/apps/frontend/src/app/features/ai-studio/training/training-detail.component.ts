/**
 * Phase 2.2 — Training Detail page.
 *
 * - Header card: status, progress, base model, epochs, dataset link.
 * - Live training log streamed via ``WS /ws/training-log/{job_id}``.
 * - ECharts loss curve auto-built from per-epoch progress events
 *   ("epoch" events carry epoch + progress, so we can plot mAP / loss when
 *   the worker emits them via ``extra`` in future iterations).
 * - "Promote to AIModel" CTA wires the result weights into ``AIModel`` so a
 *   pipeline can immediately use it.
 *
 * The detail page polls ``/train/{id}`` every 10s so cancellation / failure
 * states still propagate when the WS dropped or the job already finished.
 */
import { CommonModule, DatePipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  OnDestroy,
  OnInit,
  computed,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatChipsModule } from '@angular/material/chips';
import { MatDialog, MatDialogModule, MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatSelectModule } from '@angular/material/select';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatTooltipModule } from '@angular/material/tooltip';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { NgxEchartsDirective } from 'ngx-echarts';
import { ToastrService } from 'ngx-toastr';
import { interval } from 'rxjs';

import { AIStudioService } from '@app/core/services/ai-studio.service';
import { AlgorithmService } from '@app/core/services/algorithm.service';
import { ChartThemeService } from '@app/core/services/chart-theme.service';
import { WebSocketService } from '@app/core/services/websocket.service';
import { AlgorithmDefinition } from '@app/core/models';
import { isPromotableAlgorithmType } from '@app/core/utils/algorithm-model-match';
import {
  TrainingJobResponse,
  TrainingResultsCurve,
  TrainingRunArtifactsResponse,
} from '@app/core/models';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import '@app/core/echarts/register-echarts-gl';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import {
  extractTrainingScalars,
  formatMetricPercent,
  hasTrainingScalars,
} from '@app/core/utils/training-metrics';
import { buildTrainingMetrics3DChartOptions } from '@app/core/utils/training-metrics-3d-chart';
import { DetailHeaderComponent } from '@app/shared/components/detail-header/detail-header.component';

interface LogEntry {
  ts: string;
  kind: string;
  message: string;
  epoch?: number;
  total_epochs?: number;
  progress?: number;
}

@Component({
  selector: 'app-training-detail-promote-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    CommonModule,
    FormsModule,
    TranslateModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatSlideToggleModule,
    IvapFormFieldDirective,
  ],
  template: `
    <h2 mat-dialog-title>{{ 'AI_STUDIO.PROMOTE_TITLE' | translate }}</h2>
    <mat-dialog-content class="space-y-3 !pt-2 min-w-[360px]">
      <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline" class="w-full">
        <mat-label>{{ 'COMMON.NAME' | translate }}</mat-label>
        <input matInput [(ngModel)]="name" />
      </mat-form-field>
      <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline" class="w-full">
        <mat-label>{{ 'AI_STUDIO.PROMOTE_ALGORITHM' | translate }}</mat-label>
        <mat-select [(ngModel)]="algorithmCode" (ngModelChange)="onAlgorithmChange($event)" required>
          @for (algo of promotableAlgorithms(); track algo.code) {
            <mat-option [value]="algo.code">{{ algo.name }} ({{ algo.code }})</mat-option>
          }
        </mat-select>
      </mat-form-field>
      <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline" class="w-full">
        <mat-label>{{ 'AI_STUDIO.MODEL_TYPE' | translate }}</mat-label>
        <mat-select [(ngModel)]="modelType">
          <mat-option value="yolov8">yolov8</mat-option>
          <mat-option value="yolov8_seg">yolov8_seg</mat-option>
          <mat-option value="yolov8_pose">yolov8_pose</mat-option>
        </mat-select>
      </mat-form-field>
      <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline" class="w-full">
        <mat-label>{{ 'AI_STUDIO.MODEL_VERSION' | translate }}</mat-label>
        <input matInput [(ngModel)]="version" placeholder="e.g. v2.1" />
      </mat-form-field>
      <mat-slide-toggle [(ngModel)]="setActive" color="primary">
        {{ 'AI_STUDIO.PROMOTE_SET_ACTIVE' | translate }}
      </mat-slide-toggle>
      <p class="text-xs m-0 mt-1" style="color: var(--text-muted);">
        {{ 'AI_STUDIO.PROMOTE_SET_ACTIVE_HINT' | translate }}
      </p>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button (click)="ref.close()">{{ 'COMMON.CANCEL' | translate }}</button>
      <button
        mat-flat-button
        color="primary"
        (click)="ref.close({ name, algorithmCode, modelType, version, setActive })"
        [disabled]="!name.trim() || !algorithmCode"
      >
        {{ 'AI_STUDIO.PROMOTE_BTN' | translate }}
      </button>
    </mat-dialog-actions>
  `,
})
export class TrainingDetailPromoteDialogComponent implements OnInit {
  private algorithmService = inject(AlgorithmService);

  ref = inject(MatDialogRef<TrainingDetailPromoteDialogComponent>);
  data = inject<{ defaultName?: string }>(MAT_DIALOG_DATA);
  name = this.data?.defaultName ?? '';
  algorithmCode = '';
  modelType = 'yolov8';
  version = '';
  setActive = true;
  promotableAlgorithms = signal<AlgorithmDefinition[]>([]);

  ngOnInit(): void {
    this.algorithmService.list({ is_active: true }).subscribe({
      next: (rows) => {
        const filtered = rows.filter((a) => isPromotableAlgorithmType(a.model_type));
        this.promotableAlgorithms.set(filtered);
        if (filtered.length && !this.algorithmCode) {
          this.onAlgorithmChange(filtered[0].code);
        }
      },
    });
  }

  onAlgorithmChange(code: string): void {
    this.algorithmCode = code;
    const algo = this.promotableAlgorithms().find((a) => a.code === code);
    if (algo?.model_type) {
      this.modelType = algo.model_type;
    }
  }
}

@Component({
  selector: 'app-training-detail',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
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
    MatChipsModule,
    MatProgressBarModule,
    MatProgressSpinnerModule,
    DetailHeaderComponent,
  ],
  templateUrl: './training-detail.component.html',
})
export class TrainingDetailComponent implements OnDestroy {
  private route = inject(ActivatedRoute);
  private studio = inject(AIStudioService);
  private wsService = inject(WebSocketService);
  private chartTheme = inject(ChartThemeService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private dialog = inject(MatDialog);

  readonly logContainer = viewChild<ElementRef<HTMLDivElement>>('logContainer');

  readonly id = signal<string>('');
  readonly job = signal<TrainingJobResponse | null>(null);
  readonly runArtifacts = signal<TrainingRunArtifactsResponse | null>(null);
  readonly artifactImageUrls = signal<Record<string, string>>({});
  readonly artifactsLoading = signal(false);
  readonly logs = signal<LogEntry[]>([]);
  /** True when progress chart epochs were rebuilt from persisted results.csv (not live WS). */
  readonly progressCurveFromArtifacts = signal(false);
  readonly busy = signal(false);
  private artifactObjectUrls: string[] = [];

  readonly statusColor = computed<string>(() => {
    const s = this.job()?.status ?? '';
    if (s === 'completed') return 'var(--accent-green)';
    if (s === 'running') return 'var(--accent-cyan)';
    if (s === 'failed') return 'var(--accent-red)';
    return 'var(--text-muted)';
  });

  readonly trainingScalars = computed(() => extractTrainingScalars(this.job()?.metrics));

  readonly hasTrainingMetrics = computed(() => hasTrainingScalars(this.job()?.metrics));

  protected readonly formatMetricPercent = formatMetricPercent;

  readonly progressChartOptions = computed(() => {
    this.chartTheme.themeEpoch();
    const entries = this.logs().filter((l) => l.kind === 'epoch');
    if (entries.length === 0) return null;
    const theme = this.chartTheme;
    return {
      tooltip: theme.tooltipAxis(),
      grid: { left: 50, right: 16, top: 24, bottom: 30 },
      xAxis: {
        type: 'category',
        data: entries.map((e) => `${e.epoch ?? ''}`),
        axisLine: { lineStyle: { color: theme.axisLine } },
        axisLabel: { color: theme.axisLabel },
        name: 'epoch',
        nameTextStyle: { color: theme.nameText },
      },
      yAxis: theme.yAxisValue('progress %'),
      series: [
        {
          type: 'line',
          smooth: true,
          showSymbol: false,
          areaStyle: { color: 'rgba(6,182,212,0.15)' },
          lineStyle: { color: theme.seriesCyan, width: 2 },
          data: entries.map((e) => e.progress ?? 0),
        },
      ],
    };
  });

  readonly metrics3DChartOptions = computed(() => {
    this.chartTheme.themeEpoch();
    const curve = this.runArtifacts()?.curve;
    if (!curve?.series?.length) return null;
    const theme = this.chartTheme;
    return buildTrainingMetrics3DChartOptions(curve, {
      tooltipBg: theme.tooltipBg,
      tooltipBorder: theme.tooltipBorder,
      tooltipText: theme.tooltipText,
      axisLabel: theme.axisLabel,
      labelMuted: theme.labelMuted,
      palette: theme.palette,
    });
  });

  readonly lossChartOptions = computed(() => {
    this.chartTheme.themeEpoch();
    const curve = this.runArtifacts()?.curve;
    if (!curve?.series?.length) return null;
    const theme = this.chartTheme;
    return {
      tooltip: theme.tooltipAxis(),
      legend: {
        bottom: 0,
        textStyle: { color: theme.labelMuted, fontSize: 10 },
      },
      grid: { left: 52, right: 16, top: 24, bottom: 48 },
      xAxis: {
        type: 'category',
        data: curve.epochs.map((e) => String(e)),
        axisLine: { lineStyle: { color: theme.axisLine } },
        axisLabel: { color: theme.axisLabel },
        name: 'epoch',
        nameTextStyle: { color: theme.nameText },
      },
      yAxis: theme.yAxisValue(''),
      series: curve.series.map((s) => ({
        name: s.name,
        type: 'line',
        smooth: true,
        showSymbol: false,
        data: s.values,
      })),
    };
  });

  readonly imageArtifacts = computed(() =>
    (this.runArtifacts()?.artifacts ?? []).filter((a) => a.kind === 'image'),
  );

  constructor() {
    this.route.paramMap.subscribe((pm) => {
      this.id.set(pm.get('id') ?? '');
      this.bootstrap();
    });

    interval(10_000)
      .pipe(takeUntilDestroyed())
      .subscribe(() => this.refreshJob());
  }

  ngOnDestroy(): void {
    this.revokeArtifactUrls();
  }

  private bootstrap(): void {
    const id = this.id();
    if (!id) return;
    this.logs.set([]);
    this.progressCurveFromArtifacts.set(false);
    this.runArtifacts.set(null);
    this.revokeArtifactUrls();
    this.refreshJob();
    this.studio.getTrainingProgress(id).subscribe({
      next: (p) => {
        if (p && p.status) {
          this.appendLog({
            ts: new Date().toISOString(),
            kind: p.status,
            message: `progress=${p.progress ?? 0}%${p.epoch !== undefined ? `, epoch=${p.epoch}` : ''}`,
            epoch: p.epoch,
            total_epochs: p.total_epochs,
            progress: p.progress ?? 0,
          });
        }
      },
      error: () => {/* job may not exist yet */},
    });

    this.wsService
      .connectTrainingLog(id)
      .pipe(takeUntilDestroyed())
      .subscribe({
        next: (evt) => {
          const e = evt as Record<string, unknown>;
          this.appendLog({
            ts: String(e['ts'] ?? new Date().toISOString()),
            kind: String(e['kind'] ?? 'info'),
            message: String(e['message'] ?? ''),
            epoch: Number(e['epoch']) || undefined,
            total_epochs: Number(e['total_epochs']) || undefined,
            progress: Number(e['progress']) || undefined,
          });
          // Surface completion → refresh job state
          if (e['kind'] === 'completed' || e['kind'] === 'failed') {
            this.refreshJob();
          }
        },
        error: () => {/* swallow — auto-retry handled by service */},
      });
  }

  private refreshJob(): void {
    const id = this.id();
    if (!id) return;
    this.studio.getTrainingJob(id).subscribe({
      next: (j) => {
        this.job.set(j);
        if (j.status === 'completed' || j.status === 'failed') {
          this.loadRunArtifacts();
        }
      },
      error: () => {/* keep prior state */},
    });
  }

  private loadRunArtifacts(): void {
    const id = this.id();
    if (!id) return;
    this.artifactsLoading.set(true);
    this.studio.getTrainingRunArtifacts(id).subscribe({
      next: (res) => {
        this.runArtifacts.set(res);
        this.artifactsLoading.set(false);
        this.hydrateProgressChartFromArtifacts(res.curve);
        this.loadArtifactPreviews(res);
      },
      error: () => {
        this.artifactsLoading.set(false);
        this.runArtifacts.set(null);
      },
    });
  }

  private loadArtifactPreviews(res: TrainingRunArtifactsResponse): void {
    this.revokeArtifactUrls();
    const id = this.id();
    const images = res.artifacts.filter((a) => a.kind === 'image');
    if (!images.length) return;
    for (const art of images) {
      this.studio.fetchTrainingArtifactBlob(id, art.name).subscribe({
        next: (blob) => {
          if (!blob?.size) return;
          const url = URL.createObjectURL(blob);
          this.artifactObjectUrls.push(url);
          this.artifactImageUrls.update((m) => ({ ...m, [art.name]: url }));
        },
        error: () => {
          this.toastr.warning(
            this.translate.instant('AI_STUDIO.ARTIFACT_LOAD_FAIL', { name: art.name }),
            this.translate.instant('TOAST.ERROR'),
            { timeOut: 5000 },
          );
        },
      });
    }
  }

  private revokeArtifactUrls(): void {
    for (const url of this.artifactObjectUrls) {
      URL.revokeObjectURL(url);
    }
    this.artifactObjectUrls = [];
    this.artifactImageUrls.set({});
  }

  protected downloadArtifact(filename: string): void {
    const id = this.id();
    this.studio.fetchTrainingArtifactBlob(id, filename).subscribe({
      next: (blob) => {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        a.click();
        URL.revokeObjectURL(url);
      },
    });
  }

  /**
   * Live WS epoch events are not stored server-side. For completed jobs, rebuild a
   * progress-% curve from Ultralytics results.csv so revisiting the page still shows a chart.
   */
  private hydrateProgressChartFromArtifacts(curve: TrainingResultsCurve | null | undefined): void {
    if (!curve?.epochs?.length || this.logs().some((l) => l.kind === 'epoch')) {
      return;
    }
    const totalEpoch = curve.epochs[curve.epochs.length - 1] ?? curve.epochs.length;
    const entries: LogEntry[] = curve.epochs.map((ep) => ({
      ts: new Date().toISOString(),
      kind: 'epoch',
      message: `epoch ${ep}/${totalEpoch}`,
      epoch: ep,
      total_epochs: totalEpoch,
      progress: Math.min(99, Math.round((ep / Math.max(totalEpoch, 1)) * 100)),
    }));
    this.progressCurveFromArtifacts.set(true);
    this.logs.set(entries);
  }

  private appendLog(entry: LogEntry): void {
    if (entry.kind === 'epoch') {
      this.progressCurveFromArtifacts.set(false);
    }
    const next = [...this.logs(), entry];
    if (next.length > 500) next.splice(0, next.length - 500);
    this.logs.set(next);
    // Scroll to bottom on next animation frame
    queueMicrotask(() => {
      const el = this.logContainer()?.nativeElement;
      if (el) el.scrollTop = el.scrollHeight;
    });
  }

  cancel(): void {
    const id = this.id();
    if (!id) return;
    this.studio.cancelTrainingJob(id).subscribe({
      next: () => {
        this.toastr.success(this.translate.instant('TOAST.SUCCESS'));
        this.refreshJob();
      },
      error: (err) =>
        this.toastr.error(err?.error?.detail ?? this.translate.instant('TOAST.ERROR')),
    });
  }

  resume(): void {
    const id = this.id();
    if (!id) return;
    this.busy.set(true);
    this.studio.resumeTrainingJob(id).subscribe({
      next: () => {
        this.busy.set(false);
        this.toastr.success(this.translate.instant('AI_STUDIO.RESUME_OK'));
        this.refreshJob();
      },
      error: (err) => {
        this.busy.set(false);
        this.toastr.error(err?.error?.detail ?? this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  promote(): void {
    const j = this.job();
    if (!j) return;
    this.dialog
      .open(TrainingDetailPromoteDialogComponent, {
        ...APP_M3_DIALOG_DEFAULTS,
        data: { defaultName: `${j.base_model} fine-tune ${j.id.slice(0, 6)}` },
      })
      .afterClosed()
      .subscribe(
        (
          result:
            | {
                name: string;
                algorithmCode: string;
                modelType: string;
                version: string;
                setActive: boolean;
              }
            | undefined,
        ) => {
        if (!result) return;
        this.busy.set(true);
        this.studio
          .promoteTrainingJob(this.id(), {
            name: result.name,
            algorithm_code: result.algorithmCode,
            model_type: result.modelType,
            version: result.version || null,
            set_active: result.setActive,
          })
          .subscribe({
            next: () => {
              this.busy.set(false);
              this.toastr.success(this.translate.instant('AI_STUDIO.PROMOTE_OK'));
            },
            error: (err) => {
              this.busy.set(false);
              this.toastr.error(err?.error?.detail ?? this.translate.instant('TOAST.ERROR'));
            },
          });
      });
  }
}
