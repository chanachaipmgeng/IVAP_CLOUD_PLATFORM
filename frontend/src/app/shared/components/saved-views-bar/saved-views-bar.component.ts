import { Component, effect, inject, input, output, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSelectModule } from '@angular/material/select';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { APP_DIALOG_DEFAULTS } from '../../../core/dialog/app-dialog-defaults';
import { EnterpriseService } from '../../../core/services/enterprise.service';
import {
  SavedViewNameDialogComponent,
  SavedViewNameDialogResult,
} from '../saved-view-name-dialog/saved-view-name-dialog.component';
import {
  ConfirmDialogComponent,
  ConfirmDialogData,
} from '../confirm-dialog/confirm-dialog.component';
import { IvapFormFieldDirective } from '../ivap-form-field/ivap-form-field.directive';
import { MatFormFieldModule } from '@angular/material/form-field';
import { IVAP_FIELD_WIDTH_SAVED_VIEW } from '../ivap-form-field/ivap-form-field.constants';

@Component({
  selector: 'app-saved-views-bar',
  standalone: true,
  imports: [
    MatSelectModule,
    MatFormFieldModule,
    IvapFormFieldDirective,
    MatButtonModule,
    MatIconModule,
    MatTooltipModule,
    TranslateModule,
  ],
  template: `
    <div class="flex flex-wrap items-end gap-2">
      <mat-form-field ivapField="toolbar" [ivapFieldWidth]="fieldWidthSavedView">
        <mat-label>{{ 'ENTERPRISE.SAVED_VIEWS' | translate }}</mat-label>
        <mat-select
          [value]="selectedSavedViewId()"
          (selectionChange)="onSelectView($event.value)"
        >
          <mat-option value="">{{ 'ENTERPRISE.SAVED_VIEW_NONE' | translate }}</mat-option>
          @for (v of savedViews(); track v.id) {
            <mat-option [value]="v.id">{{ v.name }}</mat-option>
          }
        </mat-select>
      </mat-form-field>
      <button
        mat-stroked-button
        type="button"
        class="btn-cyber-secondary !rounded-lg !mb-1"
        (click)="saveCurrentView()"
      >
        <mat-icon class="!text-base mr-1">bookmark_add</mat-icon>
        {{ 'ENTERPRISE.SAVED_VIEW_SAVE' | translate }}
      </button>
      @if (selectedSavedViewId()) {
        <button
          mat-icon-button
          type="button"
          class="!mb-1"
          [matTooltip]="'ENTERPRISE.SAVED_VIEW_DELETE' | translate"
          (click)="deleteSelectedSavedView()"
        >
          <mat-icon style="color: var(--accent-red);">delete</mat-icon>
        </button>
      }
    </div>
  `,
})
export class SavedViewsBarComponent {
  protected readonly fieldWidthSavedView = IVAP_FIELD_WIDTH_SAVED_VIEW;

  readonly pageKey = input.required<string>();
  readonly filters = input.required<Record<string, unknown>>();
  readonly filtersApply = output<Record<string, unknown>>();

  private enterpriseService = inject(EnterpriseService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  savedViews = signal<{ id: string; name: string; filters: Record<string, unknown> }[]>([]);
  selectedSavedViewId = signal<string>('');

  constructor() {
    effect(() => {
      const key = this.pageKey();
      if (key) this.loadSavedViews(key);
    });
  }

  private loadSavedViews(pageKey: string): void {
    this.enterpriseService.listSavedViews(pageKey).subscribe({
      next: (rows) =>
        this.savedViews.set(
          rows.map((r) => ({
            id: r.id,
            name: r.name,
            filters: (r.filters ?? {}) as Record<string, unknown>,
          })),
        ),
      error: () => this.savedViews.set([]),
    });
  }

  onSelectView(viewId: string): void {
    this.selectedSavedViewId.set(viewId);
    if (!viewId) return;
    const view = this.savedViews().find((v) => v.id === viewId);
    if (view?.filters) {
      this.filtersApply.emit(view.filters);
    }
  }

  saveCurrentView(): void {
    this.dialog
      .open(SavedViewNameDialogComponent, {
        ...APP_DIALOG_DEFAULTS,
        data: { titleKey: 'ENTERPRISE.SAVED_VIEW_SAVE_TITLE' },
      })
      .afterClosed()
      .subscribe((result: SavedViewNameDialogResult | undefined) => {
        if (!result?.name) return;
        this.enterpriseService
          .createSavedView({
            page_key: this.pageKey(),
            name: result.name,
            filters: this.filters(),
            is_shared: result.is_shared,
          })
          .subscribe({
            next: () => {
              this.toastr.success(this.translate.instant('ENTERPRISE.SAVED_VIEW_SAVED'));
              this.loadSavedViews(this.pageKey());
            },
            error: (err) =>
              this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR')),
          });
      });
  }

  deleteSelectedSavedView(): void {
    const id = this.selectedSavedViewId();
    if (!id) return;
    this.dialog
      .open(ConfirmDialogComponent, {
        ...APP_DIALOG_DEFAULTS,
        data: {
          title: this.translate.instant('ENTERPRISE.SAVED_VIEW_DELETE_TITLE'),
          message: this.translate.instant('ENTERPRISE.SAVED_VIEW_DELETE_CONFIRM'),
          confirmText: this.translate.instant('COMMON.DELETE'),
          color: 'warn',
        } as ConfirmDialogData,
      })
      .afterClosed()
      .subscribe((ok) => {
        if (!ok) return;
        this.enterpriseService.deleteSavedView(id).subscribe({
          next: () => {
            this.selectedSavedViewId.set('');
            this.loadSavedViews(this.pageKey());
            this.toastr.success(this.translate.instant('ENTERPRISE.SAVED_VIEW_DELETED'));
          },
          error: (err) =>
            this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR')),
        });
      });
  }
}
