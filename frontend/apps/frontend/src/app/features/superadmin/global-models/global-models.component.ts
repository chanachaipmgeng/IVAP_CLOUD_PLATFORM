import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatDialog } from '@angular/material/dialog';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { AIModelService } from '@app/core/services/ai-model.service';
import { AIModelResponse } from '@app/core/models';
// Dialog dynamically imported in openDialog(); keep only the payload type.
import type { AIModelDialogPayload } from '@app/shared/components/ai-model-dialog/ai-model-dialog.component';
import { SkeletonLoaderComponent } from '@app/shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '@app/shared/components/empty-state/empty-state.component';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import {
  IVAP_FIELD_WIDTH_FILTER_MD,
  IVAP_FIELD_WIDTH_FILTER_SEARCH,
} from '@app/shared/components/ivap-form-field/ivap-form-field.constants';

@Component({
  selector: 'app-global-models',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatChipsModule,
    MatTooltipModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    TranslateModule,
    PageHeaderComponent,
    SkeletonLoaderComponent,
    EmptyStateComponent,
    IvapFormFieldDirective,
  ],
  templateUrl: './global-models.component.html',
})
export class GlobalModelsComponent implements OnInit {
  private aiModelService = inject(AIModelService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  models = signal<AIModelResponse[]>([]);
  loading = signal(false);
  /** True when the last fetch failed — inline error+retry vs empty state. */
  loadError = signal(false);
  displayedColumns = ['name', 'company', 'model_type', 'version', 'is_active', 'actions'];

  readonly fieldWidthSearch = IVAP_FIELD_WIDTH_FILTER_SEARCH;
  readonly fieldWidthMd = IVAP_FIELD_WIDTH_FILTER_MD;

  searchQuery = signal('');
  companyFilter = signal('');

  /** Distinct tenant names for the company filter select. */
  companyOptions = computed(() => {
    const names = new Set<string>();
    for (const m of this.models()) {
      if (m.company_name) names.add(m.company_name);
    }
    return [...names].sort((a, b) => a.localeCompare(b));
  });

  filteredModels = computed(() => {
    const q = this.searchQuery().trim().toLowerCase();
    const company = this.companyFilter();
    return this.models().filter((m) => {
      if (company && m.company_name !== company) return false;
      if (q && !m.name.toLowerCase().includes(q)) return false;
      return true;
    });
  });

  onSearchInput(event: Event): void {
    this.searchQuery.set((event.target as HTMLInputElement).value);
  }

  ngOnInit(): void { this.loadModels(); }

  loadModels(): void {
    this.loading.set(true);
    this.loadError.set(false);
    this.aiModelService.list().subscribe({
      next: (data) => {
        this.models.set(data);
        this.loading.set(false);
      },
      error: (err) => {
        this.loading.set(false);
        this.loadError.set(true);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  async openDialog(model?: AIModelResponse): Promise<void> {
    const data: AIModelDialogPayload | null = model
      ? { model, mode: 'superadmin' }
      : null;
    const { AIModelDialogComponent } = await import('@app/shared/components/ai-model-dialog/ai-model-dialog.component');
    this.dialog
      .open(AIModelDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data })
      .afterClosed()
      .subscribe((result) => {
        if (result) this.loadModels();
      });
  }
}
