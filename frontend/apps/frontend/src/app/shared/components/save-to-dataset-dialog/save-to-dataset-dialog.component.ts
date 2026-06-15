/**
 * Phase 2.6 — Shared "Save to dataset" dialog.
 *
 * Used by Playground / Events / Playback to copy a snapshot (or annotated
 * image / clip frame) into an existing dataset for future training. Lists
 * the user's datasets, allows entering a label, and posts to
 * ``POST /ai-studio/datasets/{id}/save-image`` with the source path
 * (URL like ``/snapshots/...`` is mapped on the server to its on-disk path).
 */
import { CommonModule } from '@angular/common';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import {
  MAT_DIALOG_DATA,
  MatDialogModule,
  MatDialogRef,
} from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatSelectModule } from '@angular/material/select';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';

import { AIStudioService } from '../../../core/services/ai-studio.service';
import { BBoxAnnotation, DatasetResponse } from '../../../core/models';
import { IvapFormFieldDirective } from '../ivap-form-field/ivap-form-field.directive';

export interface SaveToDatasetDialogData {
  sourcePath: string;
  defaultLabel?: string;
  suggestedAnnotations?: BBoxAnnotation[];
  sourceKind?: 'snapshot' | 'playground' | 'clip' | 'frame';
}

@Component({
  selector: 'app-save-to-dataset-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { class: 'ivap-m3-native block' },
  imports: [
    CommonModule,
    FormsModule,
    TranslateModule,
    MatDialogModule,
    MatButtonModule,
    MatIconModule,
    MatFormFieldModule,
    IvapFormFieldDirective,
    MatInputModule,
    MatSelectModule,
    MatProgressSpinnerModule,
  ],
  template: `
    <h2 mat-dialog-title class="flex items-center gap-2">
      <mat-icon style="color: var(--mat-sys-primary);">save_alt</mat-icon>
      {{ 'SAVE_TO_DATASET.TITLE' | translate }}
    </h2>
    <mat-dialog-content class="space-y-3 !pt-2 min-w-[420px]">
      <p class="text-xs m-0" style="color: var(--mat-sys-on-surface-variant);">
        {{ 'SAVE_TO_DATASET.HINT' | translate }}
      </p>
      <div
        class="text-[11px] font-mono break-all rounded-md p-2 bg-surface-inset"
        style="color: var(--mat-sys-on-surface-variant);"
      >
        {{ data.sourcePath }}
      </div>

      <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
        <mat-label>{{ 'SAVE_TO_DATASET.DATASET' | translate }}</mat-label>
        <mat-select [ngModel]="selected()" (ngModelChange)="selected.set($event)">
          @for (ds of datasets(); track ds.id) {
            <mat-option [value]="ds.id">
              {{ ds.name }}
              <span class="opacity-60">({{ ds.image_count }} images)</span>
            </mat-option>
          }
        </mat-select>
      </mat-form-field>

      <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
        <mat-label>{{ 'SAVE_TO_DATASET.LABEL' | translate }}</mat-label>
        <input matInput [ngModel]="label()" (ngModelChange)="label.set($event)" />
      </mat-form-field>

      @if ((data.suggestedAnnotations?.length || 0) > 0) {
        <p class="text-[11px]" style="color: var(--mat-sys-primary);">
          <mat-icon class="!text-[14px] align-middle">check</mat-icon>
          {{ 'SAVE_TO_DATASET.AUTO_LABELS' | translate: { count: data.suggestedAnnotations?.length } }}
        </p>
      }
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button (click)="ref.close()" [disabled]="busy()">{{ 'COMMON.CANCEL' | translate }}</button>
      <button
        mat-flat-button
        color="primary"
        (click)="save()"
        [disabled]="!selected() || busy()"
      >
        @if (busy()) {
          <mat-spinner diameter="18" class="mr-2"></mat-spinner>
        } @else {
          <mat-icon class="mr-1">save_alt</mat-icon>
        }
        {{ 'COMMON.SAVE' | translate }}
      </button>
    </mat-dialog-actions>
  `,
})
export class SaveToDatasetDialogComponent {
  data = inject<SaveToDatasetDialogData>(MAT_DIALOG_DATA);
  ref = inject(MatDialogRef<SaveToDatasetDialogComponent>);
  private studio = inject(AIStudioService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  datasets = signal<DatasetResponse[]>([]);
  selected = signal<string>('');
  label = signal<string>(this.data?.defaultLabel ?? '');
  busy = signal(false);

  constructor() {
    this.studio.listDatasets().subscribe({
      next: (rows) => {
        this.datasets.set(rows);
        if (rows.length) this.selected.set(rows[0].id);
      },
      error: () => {
        this.datasets.set([]);
      },
    });
  }

  save(): void {
    const dsId = this.selected();
    if (!dsId) return;
    this.busy.set(true);
    this.studio
      .saveImageToDataset(dsId, {
        source_path: this.data.sourcePath,
        label: this.label() || null,
        suggested_annotations: this.data.suggestedAnnotations,
      })
      .subscribe({
        next: (res) => {
          this.busy.set(false);
          this.toastr.success(this.translate.instant('SAVE_TO_DATASET.SUCCESS'));
          this.ref.close(res);
        },
        error: (err) => {
          this.busy.set(false);
          this.toastr.error(err?.error?.detail ?? this.translate.instant('TOAST.ERROR'));
        },
      });
  }
}
