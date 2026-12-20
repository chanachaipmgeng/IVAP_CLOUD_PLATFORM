import { Component, computed, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatSelectModule } from '@angular/material/select';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { Subscription, firstValueFrom, interval } from 'rxjs';
import { AIStudioService } from '@app/core/services/ai-studio.service';
import { AIModelService } from '@app/core/services/ai-model.service';
import { AuthService } from '@app/core/services/auth.service';
import {
  AIModelListItem,
  DatasetResponse,
  DatasetVersionResponse,
  ModelCompareResponse,
  ModelCompareSide,
  ModelEvaluation,
} from '@app/core/models';
import { AiStudioSectionHeaderComponent } from '@app/features/ai-studio/ai-studio-section-header.component';
import { EmptyStateComponent } from '@app/shared/components/empty-state/empty-state.component';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';

@Component({
  selector: 'app-model-compare',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    FormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatIconModule,
    MatSelectModule,
    TranslateModule,
    AiStudioSectionHeaderComponent,
    EmptyStateComponent,
    IvapFormFieldDirective,
  ],
  templateUrl: './model-compare.component.html',
  styleUrl: './model-compare.component.scss',
})
export class ModelCompareComponent implements OnInit, OnDestroy {
  private studio = inject(AIStudioService);
  private modelsApi = inject(AIModelService);
  private auth = inject(AuthService);
  private route = inject(ActivatedRoute);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  models = signal<AIModelListItem[]>([]);
  datasets = signal<DatasetResponse[]>([]);
  versions = signal<DatasetVersionResponse[]>([]);
  leftId = signal('');
  rightId = signal('');
  datasetId = signal('');
  versionId = signal('');
  compare = signal<ModelCompareResponse | null>(null);
  loading = signal(false);
  evaluating = signal<'left' | 'right' | null>(null);
  private poll?: Subscription;
  private companyId: string | undefined;

  readonly yoloModels = computed(() =>
    this.models().filter((m) => {
      const t = (m.model_type ?? '').toLowerCase();
      return t.includes('yolo') || t === 'object_detection';
    }),
  );

  readonly classRows = computed(() => {
    const data = this.compare();
    if (!data) return [] as { name: string; left: string; right: string }[];
    const names = new Set<string>();
    for (const side of [data.left, data.right]) {
      for (const name of side.class_list ?? []) names.add(name);
      for (const name of side.evaluation?.class_names ?? []) names.add(name);
      for (const name of Object.keys(side.evaluation?.per_class ?? {})) names.add(name);
    }
    return [...names].sort().map((name) => ({
      name,
      left: this.classMetric(data.left, name),
      right: this.classMetric(data.right, name),
    }));
  });

  ngOnInit(): void {
    const queryCompany = this.route.snapshot.queryParamMap.get('company_id')?.trim();
    this.auth.getMe().subscribe({
      next: (me) => {
        this.companyId = queryCompany || me.company_id || undefined;
        this.modelsApi.listForCompany(this.companyId).subscribe({
          next: (rows) => this.models.set(rows ?? []),
          error: (err) => this.toastErr(err),
        });
        this.studio.listDatasets().subscribe({
          next: (rows) => this.datasets.set(rows ?? []),
          error: (err) => this.toastErr(err),
        });
      },
      error: (err) => this.toastErr(err),
    });
  }

  ngOnDestroy(): void {
    this.poll?.unsubscribe();
  }

  onDatasetChange(id: string): void {
    this.datasetId.set(id);
    this.versionId.set('');
    this.versions.set([]);
    if (!id) return;
    this.studio.listDatasetVersions(id).subscribe({
      next: (rows) => this.versions.set(rows ?? []),
      error: (err) => this.toastErr(err),
    });
  }

  runCompare(): void {
    if (!this.leftId() || !this.rightId() || this.leftId() === this.rightId()) {
      this.toastr.warning(this.translate.instant('MODEL_COMPARE.PICK_TWO'));
      return;
    }
    this.loading.set(true);
    this.studio.compareModels(this.leftId(), this.rightId(), this.companyId).subscribe({
      next: (res) => {
        this.compare.set(res);
        this.loading.set(false);
      },
      error: (err) => {
        this.loading.set(false);
        this.toastErr(err);
      },
    });
  }

  evaluate(side: 'left' | 'right'): void {
    const modelId = side === 'left' ? this.leftId() : this.rightId();
    if (!modelId || !this.datasetId()) {
      this.toastr.warning(this.translate.instant('MODEL_COMPARE.NEED_DATASET'));
      return;
    }
    this.evaluating.set(side);
    this.modelsApi
      .evaluate(modelId, {
        dataset_id: this.datasetId(),
        dataset_version_id: this.versionId() || null,
        split: 'val',
      }, this.companyId)
      .subscribe({
        next: (row) => this.waitForEvaluation(modelId, row.id, side),
        error: (err) => {
          this.evaluating.set(null);
          this.toastErr(err);
        },
      });
  }

  metric(side: ModelCompareSide | undefined, keys: string[]): string {
    const metrics = side?.evaluation?.metrics;
    if (!metrics) return '—';
    for (const key of keys) {
      const value = metrics[key];
      if (typeof value === 'number' && Number.isFinite(value)) {
        return `${(value * 100).toFixed(1)}%`;
      }
    }
    return '—';
  }

  private classMetric(side: ModelCompareSide, name: string): string {
    const row = side.evaluation?.per_class?.[name];
    if (!row || row.AP50 == null) return '—';
    return `${(row.AP50 * 100).toFixed(1)}%`;
  }

  private waitForEvaluation(modelId: string, evaluationId: string, side: 'left' | 'right'): void {
    this.poll?.unsubscribe();
    let attempts = 0;
    this.poll = interval(3000).subscribe(() => {
      attempts += 1;
      void this.checkEvaluation(modelId, evaluationId, side, attempts);
    });
    void this.checkEvaluation(modelId, evaluationId, side, 0);
  }

  private async checkEvaluation(
    modelId: string,
    evaluationId: string,
    side: 'left' | 'right',
    attempts: number,
  ): Promise<void> {
    try {
      const list = await firstValueFrom(this.modelsApi.listEvaluations(modelId, this.companyId));
      const row = (list.items ?? []).find((item: ModelEvaluation) => item.id === evaluationId);
      if (!row || row.status === 'queued' || row.status === 'running') {
        if (attempts > 40) {
          this.poll?.unsubscribe();
          this.evaluating.set(null);
          this.toastr.warning(this.translate.instant('MODEL_COMPARE.EVAL_TIMEOUT'));
        }
        return;
      }
      this.poll?.unsubscribe();
      this.evaluating.set(null);
      if (row.status === 'failed') {
        this.toastr.error(row.error_message || this.translate.instant('TOAST.ERROR'));
      }
      if (this.leftId() && this.rightId() && this.leftId() !== this.rightId()) {
        this.runCompare();
      }
    } catch (err) {
      this.poll?.unsubscribe();
      this.evaluating.set(null);
      this.toastErr(err as { error?: { detail?: string } });
    }
  }

  private toastErr(err: { error?: { detail?: string } }): void {
    this.toastr.error(
      err.error?.detail || this.translate.instant('TOAST.ERROR'),
      this.translate.instant('TOAST.ERROR'),
    );
  }
}
