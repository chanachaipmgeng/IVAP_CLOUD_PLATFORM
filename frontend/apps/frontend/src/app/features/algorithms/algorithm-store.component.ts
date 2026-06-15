import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatInputModule } from '@angular/material/input';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { APP_M3_DIALOG_DEFAULTS } from '../../core/dialog/app-dialog-defaults';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { takeUntilDestroyed, toObservable, toSignal } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, map, switchMap } from 'rxjs/operators';
import { of } from 'rxjs';
import { TranslateModule } from '@ngx-translate/core';
import { AlgorithmService } from '../../core/services/algorithm.service';
import { AIModelService } from '../../core/services/ai-model.service';
import { TokenService } from '../../core/services/token.service';
import { AlgorithmCategory, AlgorithmDefinition, AIModelListItem } from '../../core/models';
import { countReadyModelsForAlgorithm } from '../../core/utils/algorithm-model-match';
import { IvapFormFieldDirective } from '../../shared/components/ivap-form-field/ivap-form-field.directive';
import { MatFormFieldModule } from '@angular/material/form-field';
import { IVAP_FIELD_WIDTH_FILTER_SEARCH_FLEX } from '../../shared/components/ivap-form-field/ivap-form-field.constants';
import { AlgorithmDetailDialogComponent } from './algorithm-detail-dialog.component';

const CATEGORY_LABELS: Record<string, string> = {
  safety_ppe: 'Safety & PPE',
  fire_hazard: 'Fire & Hazard',
  intrusion_security: 'Intrusion & Security',
  behavior_analysis: 'Behavior Analysis',
  crowd_counting: 'Crowd & Counting',
  vehicle_traffic: 'Vehicle & Traffic',
  environmental: 'Environmental',
  industrial_equipment: 'Industrial Equipment',
  face_recognition: 'Face Recognition',
  object_detection: 'Object Detection',
  maritime: 'Maritime',
  custom: 'Custom',
};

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
  ],
  templateUrl: './algorithm-store.component.html',
})
export class AlgorithmStoreComponent implements OnInit {
  readonly fieldWidthSearchFlex = IVAP_FIELD_WIDTH_FILTER_SEARCH_FLEX;

  private algorithmService = inject(AlgorithmService);
  private aiModelService = inject(AIModelService);
  private tokenService = inject(TokenService);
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
    return CATEGORY_LABELS[cat] || cat;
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
