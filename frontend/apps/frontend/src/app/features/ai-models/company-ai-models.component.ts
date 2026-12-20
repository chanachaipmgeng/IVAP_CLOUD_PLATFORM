import { DatePipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { takeUntilDestroyed, toObservable, toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { distinctUntilChanged, map } from 'rxjs/operators';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { AIModelService } from '@app/core/services/ai-model.service';
import { TokenService } from '@app/core/services/token.service';
import { AIModelListItem, AIModelVersionCompareResponse } from '@app/core/models';
import {
  canTestModelInPlayground,
  formatModelMap50,
  modelReadinessBadge,
  playgroundAlgorithmForModel,
  weightFileLabel,
} from '@app/core/utils/ai-model-playground.util';
import {
  AIModelDialogComponent,
  AIModelDialogPayload,
} from '@app/shared/components/ai-model-dialog/ai-model-dialog.component';
import { SkeletonLoaderComponent } from '@app/shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '@app/shared/components/empty-state/empty-state.component';
import { StatisticsCardComponent } from '@app/shared/components/statistics-card/statistics-card.component';
import { KpiGridComponent } from '@app/shared/components/kpi-grid/kpi-grid.component';
import { AppBadgeComponent } from '@app/shared/components/app-badge/app-badge.component';
import { ViewToggleComponent } from '@app/shared/components/view-toggle/view-toggle.component';
import { IVAP_VIEW_CARDS_TABLE } from '@app/shared/components/view-toggle/view-toggle.presets';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { MatFormFieldModule } from '@angular/material/form-field';
import {
  IVAP_FIELD_WIDTH_FILTER_SEARCH_FLEX,
  IVAP_FIELD_WIDTH_FILTER_SM_FIXED,
} from '@app/shared/components/ivap-form-field/ivap-form-field.constants';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';

export type ModelStatusFilter = 'all' | 'active' | 'inactive';
export type ModelTypeFilter = 'all' | 'yolo' | 'face' | 'custom';

@Component({
  selector: 'app-company-ai-models',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    FormsModule,
    RouterLink,
    DatePipe,
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatInputModule,
    MatSelectModule,
    MatFormFieldModule,
    IvapFormFieldDirective,
    MatTooltipModule,
    ViewToggleComponent,
    TranslateModule,
    PageHeaderComponent,
    SkeletonLoaderComponent,
    EmptyStateComponent,
    StatisticsCardComponent,
    KpiGridComponent,
    AppBadgeComponent,
  ],
  templateUrl: './company-ai-models.component.html',
  styleUrl: './company-ai-models.component.scss',
})
export class CompanyAiModelsComponent {
  readonly viewToggleOptions = IVAP_VIEW_CARDS_TABLE;
  readonly fieldWidthSearchFlex = IVAP_FIELD_WIDTH_FILTER_SEARCH_FLEX;
  readonly fieldWidthSmFixed = IVAP_FIELD_WIDTH_FILTER_SM_FIXED;

  private aiModelService = inject(AIModelService);
  private dialog = inject(MatDialog);
  private router = inject(Router);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private tokenService = inject(TokenService);
  private route = inject(ActivatedRoute);

  models = signal<AIModelListItem[]>([]);
  loading = signal(true);
  searchQuery = signal('');
  statusFilter = signal<ModelStatusFilter>('all');
  typeFilter = signal<ModelTypeFilter>('all');
  viewMode = signal<'cards' | 'table'>('cards');
  comparingId = signal<string | null>(null);
  compareResults = signal<Record<string, AIModelVersionCompareResponse>>({});

  setViewMode(mode: string): void {
    this.viewMode.set(mode as 'cards' | 'table');
  }

  displayedColumns = [
    'name',
    'model_type',
    'metrics',
    'pipelines',
    'version',
    'status',
    'actions',
  ];

  private queryCompanyId = toSignal(
    this.route.queryParamMap.pipe(map((m) => m.get('company_id')?.trim() || null)),
    { initialValue: this.route.snapshot.queryParamMap.get('company_id')?.trim() || null },
  );

  resolvedCompanyId = computed(() => {
    const q = this.queryCompanyId();
    if (q) return q;
    return this.tokenService.getCompanyId() ?? undefined;
  });

  readonly stats = computed(() => {
    const list = this.models();
    return {
      total: list.length,
      active: list.filter((m) => m.is_active).length,
      withMetrics: list.filter((m) => m.map50 != null || m.has_promoted_evaluation).length,
      inPipelines: list.filter((m) => (m.pipelines_count ?? 0) > 0).length,
    };
  });

  readonly filteredModels = computed(() => {
    const q = this.searchQuery().trim().toLowerCase();
    const status = this.statusFilter();
    const type = this.typeFilter();
    return this.models().filter((m) => {
      if (status === 'active' && !m.is_active) return false;
      if (status === 'inactive' && m.is_active) return false;
      const mt = (m.model_type ?? '').toLowerCase();
      if (type === 'yolo' && !mt.includes('yolo')) return false;
      if (type === 'face' && !mt.includes('insight') && !mt.includes('face')) return false;
      if (type === 'custom' && (mt.includes('yolo') || mt.includes('insight') || mt.includes('face'))) {
        return false;
      }
      if (!q) return true;
      const blob = [m.name, m.model_type, m.version, m.file_path, weightFileLabel(m.file_path)]
        .join(' ')
        .toLowerCase();
      return blob.includes(q);
    });
  });

  constructor() {
    toObservable(this.resolvedCompanyId)
      .pipe(distinctUntilChanged(), takeUntilDestroyed())
      .subscribe(() => this.loadModels());
  }

  loadModels(): void {
    this.loading.set(true);
    const cid = this.resolvedCompanyId();
    this.aiModelService.listForCompany(cid).subscribe({
      next: (data) => {
        this.models.set(data ?? []);
        this.loading.set(false);
      },
      error: (err) => {
        this.loading.set(false);
        this.toastr.error(
          err.error?.detail || this.translate.instant('TOAST.ERROR'),
          this.translate.instant('TOAST.ERROR'),
        );
      },
    });
  }

  readinessBadge = modelReadinessBadge;

  formatMap50 = formatModelMap50;
  weightLabel = weightFileLabel;
  canTest = canTestModelInPlayground;

  modelClasses(model: AIModelListItem): string[] {
    if (model.class_list?.length) return model.class_list;
    const classes = model.config?.['classes'];
    return Array.isArray(classes) ? classes.map((name) => String(name)) : [];
  }

  testInPlayground(model: AIModelListItem): void {
    if (!canTestModelInPlayground(model)) {
      this.toastr.warning(
        this.translate.instant('COMPANY_AI_MODELS.TEST_DISABLED_HINT'),
        this.translate.instant('COMPANY_AI_MODELS.TEST_MODEL'),
      );
      return;
    }
    const cid = this.resolvedCompanyId();
    const path = (model.file_path ?? '').trim();
    this.router.navigate(['/app/ai-studio/playground'], {
      queryParams: {
        ...(cid ? { company_id: cid } : {}),
        model_id: model.id,
        model_path: path,
        algorithm: playgroundAlgorithmForModel(model),
      },
    });
  }

  compareVersions(model: AIModelListItem): void {
    if (this.comparingId()) return;
    this.comparingId.set(model.id);
    const cid = this.resolvedCompanyId();
    this.aiModelService
      .compareVersions(model.id, { tenantApi: true, companyId: cid ?? null })
      .subscribe({
        next: (result) => {
          this.comparingId.set(null);
          this.compareResults.update((current) => ({ ...current, [model.id]: result }));
          if (!result.available) {
            this.toastr.info(
              this.translate.instant(
                result.reason === 'need_two_versions'
                  ? 'COMPANY_AI_MODELS.COMPARE_NEED_VERSIONS'
                  : 'COMPANY_AI_MODELS.COMPARE_UNAVAILABLE',
              ),
            );
            return;
          }
          this.toastr.success(
            this.translate.instant('COMPANY_AI_MODELS.COMPARE_SCORE', {
              candidate: result.candidate_version ?? '',
              candidateScore: result.candidate_score ?? '—',
              baseline: result.baseline_version ?? '',
              baselineScore: result.baseline_score ?? '—',
            }),
          );
        },
        error: (err) => {
          this.comparingId.set(null);
          this.toastr.error(
            err.error?.detail || this.translate.instant('TOAST.ERROR'),
            this.translate.instant('TOAST.ERROR'),
          );
        },
      });
  }

  compareSummary(modelId: string): string {
    const result = this.compareResults()[modelId];
    if (!result?.available) return '';
    return this.translate.instant('COMPANY_AI_MODELS.COMPARE_SCORE', {
      candidate: result.candidate_version ?? '',
      candidateScore: result.candidate_score ?? '—',
      baseline: result.baseline_version ?? '',
      baselineScore: result.baseline_score ?? '—',
    });
  }

  openDialog(model: AIModelListItem): void {
    const payload: AIModelDialogPayload = {
      model,
      mode: 'tenant',
      apiCompanyId: this.resolvedCompanyId() ?? null,
    };
    this.dialog
      .open(AIModelDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data: payload })
      .afterClosed()
      .subscribe((result) => {
        if (result) this.loadModels();
      });
  }
}
