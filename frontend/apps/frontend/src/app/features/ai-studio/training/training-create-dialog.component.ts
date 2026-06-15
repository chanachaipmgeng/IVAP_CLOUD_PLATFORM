import { Component, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogRef, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { AIStudioService } from '../../../core/services/ai-studio.service';
import { DatasetResponse } from '../../../core/models';
import { IvapFormFieldDirective } from '../../../shared/components/ivap-form-field/ivap-form-field.directive';

export interface TrainingCreateDialogData {
  datasetId?: string;
}

@Component({
  selector: 'app-training-create-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    TranslateModule,
    IvapFormFieldDirective,
  ],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">{{ 'AI_STUDIO.TRAIN_DIALOG_TITLE' | translate }}</h2>
    <mat-dialog-content>
      <form [formGroup]="form" class="flex flex-col gap-4 mt-2">
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-label>{{ 'AI_STUDIO.TRAIN_DATASET' | translate }}</mat-label>
          <mat-select formControlName="dataset_id">
            @for (ds of datasets(); track ds.id) {
              <mat-option [value]="ds.id">{{ ds.name }} ({{ 'AI_STUDIO.TRAIN_IMG_COUNT' | translate: { count: ds.image_count } }})</mat-option>
            }
          </mat-select>
        </mat-form-field>
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-label>{{ 'AI_STUDIO.TRAIN_BASE' | translate }}</mat-label>
          <mat-select formControlName="base_model">
            <mat-option value="yolov8n.pt">{{ 'AI_STUDIO.TRAIN_YOLO_N' | translate }}</mat-option>
            <mat-option value="yolov8s.pt">{{ 'AI_STUDIO.TRAIN_YOLO_S' | translate }}</mat-option>
            <mat-option value="yolov8m.pt">{{ 'AI_STUDIO.TRAIN_YOLO_M' | translate }}</mat-option>
            <mat-option value="yolov8l.pt">{{ 'AI_STUDIO.TRAIN_YOLO_L' | translate }}</mat-option>
          </mat-select>
        </mat-form-field>
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-label>{{ 'AI_STUDIO.TRAIN_EPOCHS' | translate }}</mat-label>
          <input matInput type="number" formControlName="epochs" />
        </mat-form-field>
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-label>{{ 'AI_STUDIO.TRAIN_BATCH' | translate }}</mat-label>
          <input matInput type="number" formControlName="batch_size" />
        </mat-form-field>
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-label>{{ 'AI_STUDIO.TRAIN_IMGSZ' | translate }}</mat-label>
          <input matInput type="number" formControlName="imgsz" />
        </mat-form-field>
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-label>{{ 'AI_STUDIO.TRAIN_WORKERS' | translate }}</mat-label>
          <input matInput type="number" formControlName="workers" />
        </mat-form-field>
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-label>{{ 'AI_STUDIO.TRAIN_PATIENCE' | translate }}</mat-label>
          <input matInput type="number" formControlName="patience" />
        </mat-form-field>
        <mat-form-field ivapField="form" subscriptSizing="dynamic" appearance="outline">
          <mat-label>{{ 'AI_STUDIO.TRAIN_DEVICE' | translate }}</mat-label>
          <input matInput type="text" formControlName="device" [placeholder]="'AI_STUDIO.TRAIN_DEVICE_HINT' | translate" />
        </mat-form-field>
      </form>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button mat-dialog-close style="color: var(--text-muted);">{{ 'COMMON.CANCEL' | translate }}</button>
      <button mat-flat-button color="primary" [disabled]="saving() || form.invalid" (click)="save()">
        {{ saving() ? ('AI_STUDIO.TRAIN_STARTING' | translate) : ('AI_STUDIO.TRAIN_START' | translate) }}
      </button>
    </mat-dialog-actions>
  `,
})
export class TrainingCreateDialogComponent implements OnInit {
  private fb = inject(FormBuilder);
  private studioService = inject(AIStudioService);
  private dialogRef = inject(MatDialogRef<TrainingCreateDialogComponent>);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private dialogData = inject<TrainingCreateDialogData | null>(MAT_DIALOG_DATA, {
    optional: true,
  });

  datasets = signal<DatasetResponse[]>([]);
  saving = signal(false);

  form = this.fb.group({
    dataset_id: ['', Validators.required],
    base_model: ['yolov8n.pt'],
    epochs: [50, [Validators.required, Validators.min(1)]],
    batch_size: [16, [Validators.required, Validators.min(1)]],
    imgsz: [640, [Validators.required, Validators.min(32), Validators.max(1280)]],
    workers: [''],
    patience: [''],
    device: [''],
  });

  ngOnInit(): void {
    const preset = this.dialogData?.datasetId;
    if (preset) {
      this.form.patchValue({ dataset_id: preset });
    }
    this.studioService.listDatasets().subscribe({
      next: (data) => this.datasets.set(data),
    });
  }

  save(): void {
    this.saving.set(true);
    const val = this.form.getRawValue();
    const config: Record<string, string | number> = {
      epochs: Number(val.epochs),
      batch_size: Number(val.batch_size),
      imgsz: Number(val.imgsz),
    };
    const w = String(val.workers ?? '').trim();
    if (w !== '') {
      const n = parseInt(w, 10);
      if (!Number.isNaN(n) && n >= 0) {
        config['workers'] = n;
      }
    }
    const p = String(val.patience ?? '').trim();
    if (p !== '') {
      const n = parseInt(p, 10);
      if (!Number.isNaN(n) && n >= 0) {
        config['patience'] = n;
      }
    }
    const dev = String(val.device ?? '').trim();
    if (dev) {
      config['device'] = dev;
    }
    this.studioService.createTrainingJob({
      dataset_id: val.dataset_id as string,
      base_model: val.base_model as string,
      config,
    }).subscribe({
      next: () => { this.toastr.success(this.translate.instant('TOAST.TRAINING_STARTED'), this.translate.instant('TOAST.SUCCESS')); this.dialogRef.close(true); },
      error: (err: any) => { this.saving.set(false); this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR')); },
    });
  }
}
