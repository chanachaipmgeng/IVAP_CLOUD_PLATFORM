import { Component, inject, OnInit, signal } from '@angular/core';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { APP_M3_DIALOG_DEFAULTS } from '../../../core/dialog/app-dialog-defaults';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { AIModelService } from '../../../core/services/ai-model.service';
import { AIModelResponse } from '../../../core/models';
// Dialog dynamically imported in openDialog(); keep only the payload type.
import type { AIModelDialogPayload } from './ai-model-dialog.component';
import { SkeletonLoaderComponent } from '../../../shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '../../../shared/components/empty-state/empty-state.component';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';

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
    TranslateModule,
    PageHeaderComponent,
    SkeletonLoaderComponent,
    EmptyStateComponent,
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
  displayedColumns = ['name', 'model_type', 'version', 'is_active', 'actions'];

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
    const { AIModelDialogComponent } = await import('./ai-model-dialog.component');
    this.dialog
      .open(AIModelDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data })
      .afterClosed()
      .subscribe((result) => {
        if (result) this.loadModels();
      });
  }
}
