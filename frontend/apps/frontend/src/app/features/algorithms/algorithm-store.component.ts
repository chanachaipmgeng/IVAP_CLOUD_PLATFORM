import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatInputModule } from '@angular/material/input';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { takeUntilDestroyed, toObservable, toSignal } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, map, switchMap } from 'rxjs/operators';
import { of } from 'rxjs';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { AlgorithmService } from '@app/core/services/algorithm.service';
import { AIModelService } from '@app/core/services/ai-model.service';
import { TokenService } from '@app/core/services/token.service';
import { AlgorithmCategory, AlgorithmDefinition, AIModelListItem } from '@app/core/models';
import { countReadyModelsForAlgorithm } from '@app/core/utils/algorithm-model-match';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { MatFormFieldModule } from '@angular/material/form-field';
import { IVAP_FIELD_WIDTH_FILTER_SEARCH_FLEX } from '@app/shared/components/ivap-form-field/ivap-form-field.constants';
import { AlgorithmDetailDialogComponent } from './algorithm-detail-dialog.component';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';
import { EmptyStateComponent } from '@app/shared/components/empty-state/empty-state.component';
import { CarouselComponent } from '@app/shared/components/carousel/carousel.component';


@Component({
  selector: 'app-algorithm-store',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    MatCardModule,
    MatButtonModule,
    MatIconModule,
    MatChipsModule,
    MatInputModule,
    MatFormFieldModule,
    IvapFormFieldDirective,
    MatTooltipModule,
    FormsModule,
    TranslateModule,
    RouterLink,
    PageHeaderComponent,
    EmptyStateComponent,
    CarouselComponent,
  ],
  templateUrl: './algorithm-store.component.html',
})
export class AlgorithmStoreComponent implements OnInit {
  readonly fieldWidthSearchFlex = IVAP_FIELD_WIDTH_FILTER_SEARCH_FLEX;

  private algorithmService = inject(AlgorithmService);
  private aiModelService = inject(AIModelService);
  private tokenService = inject(TokenService);
  private translate = inject(TranslateService);
  private route = inject(ActivatedRoute);
  private dialog = inject(MatDialog);
  private router = inject(Router);

  algorithms = signal<AlgorithmDefinition[]>([]);
  filteredAlgorithms = signal<AlgorithmDefinition[]>([]);
  categories = signal<AlgorithmCategory[]>([]);
  selectedCategory = signal('');
  searchQuery = signal('');
  tenantModels = signal<AIModelListItem[]>([]);
  tenantModelsScope = signal<'loaded' | 'none'>('none');

  private queryCompanyId = toSignal(
    this.route.queryParamMap.pipe(map((m) => m.get('company_id')?.trim() || null)),
    { initialValue: this.route.snapshot.queryParamMap.get('company_id')?.trim() || null },
  );

  resolvedCompanyId = computed(() => {
    const q = this.queryCompanyId();
    if (q) return q;
    return this.tokenService.getCompanyId() ?? null;
  });

  readonly aiModelsLink = ['/app/ai-models'] as const;

  aiModelsQueryParams = computed(() => {
    const cid = this.resolvedCompanyId();
    return cid ? { company_id: cid } : {};
  });

  /** Hide Featured carousel when the filtered grid is small — avoids duplicating the first cards. */
  showFeaturedCarousel = computed(() => this.filteredAlgorithms().length >= 12);

  constructor() {
    toObservable(this.resolvedCompanyId)
      .pipe(
        distinctUntilChanged(),
        switchMap((cid) => {
          if (!cid) {
            this.tenantModels.set([]);
            this.tenantModelsScope.set('none');
            return of([] as AIModelListItem[]);
          }
          return this.aiModelService.listForCompany(cid);
        }),
        takeUntilDestroyed(),
      )
      .subscribe({
        next: (models) => {
          this.tenantModels.set(models);
          this.tenantModelsScope.set(this.resolvedCompanyId() ? 'loaded' : 'none');
        },
        error: () => {
          this.tenantModels.set([]);
          this.tenantModelsScope.set('none');
        },
      });
  }

  ngOnInit(): void {
    this.algorithmService.getCategories().subscribe({
      next: (cats) => this.categories.set(cats),
    });
    this.loadAlgorithms();
  }

  loadAlgorithms(): void {
    this.algorithmService.list({
      category: this.selectedCategory() || undefined,
      search: this.searchQuery() || undefined,
    }).subscribe({
      next: (data) => {
        this.algorithms.set(data);
        this.filteredAlgorithms.set(data);
      },
    });
  }

  selectCategory(category: string): void {
    this.selectedCategory.set(this.selectedCategory() === category ? '' : category);
    this.loadAlgorithms();
  }

  onSearch(): void {
    this.loadAlgorithms();
  }

  getCategoryLabel(cat: string): string {
    const key = `ALGORITHM_CATEGORY.${cat}`;
    const t = this.translate.instant(key);
    return t === key ? cat : t;
  }

  readyModelCount(algo: AlgorithmDefinition): number | null {
    if (this.tenantModelsScope() !== 'loaded') {
      return null;
    }
    return countReadyModelsForAlgorithm(algo, this.tenantModels());
  }

  openDetail(algo: AlgorithmDefinition): void {
    this.dialog.open(AlgorithmDetailDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data: algo });
  }

  applyToPipeline(algo: AlgorithmDefinition): void {
    void this.router.navigate(['/app/pipelines'], {
      queryParams: { prefill_algorithm: algo.code },
    });
  }
}
