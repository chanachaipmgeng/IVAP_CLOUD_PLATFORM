import { Component, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatDialogRef, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { ToastrService } from 'ngx-toastr';
import { AIStudioService } from '../../../core/services/ai-studio.service';
import { DatasetResponse } from '../../../core/models';

@Component({
  selector: 'app-training-create-dialog',
  standalone: true,
  imports: [ReactiveFormsModule, MatDialogModule, MatFormFieldModule, MatInputModule, MatSelectModule, MatButtonModule],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">New Training Job</h2>
    <mat-dialog-content>
      <form [formGroup]="form" class="flex flex-col gap-4 mt-2">
        <mat-form-field appearance="outline">
          <mat-label>Dataset</mat-label>
          <mat-select formControlName="dataset_id">
            @for (ds of datasets(); track ds.id) {
              <mat-option [value]="ds.id">{{ ds.name }} ({{ ds.image_count }} images)</mat-option>
            }
          </mat-select>
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Base Model</mat-label>
          <mat-select formControlName="base_model">
            <mat-option value="yolov8n.pt">YOLOv8 Nano (fastest)</mat-option>
            <mat-option value="yolov8s.pt">YOLOv8 Small</mat-option>
            <mat-option value="yolov8m.pt">YOLOv8 Medium</mat-option>
            <mat-option value="yolov8l.pt">YOLOv8 Large (most accurate)</mat-option>
          </mat-select>
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Epochs</mat-label>
          <input matInput type="number" formControlName="epochs" />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Batch Size</mat-label>
          <input matInput type="number" formControlName="batch_size" />
        </mat-form-field>
      </form>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button mat-dialog-close style="color: var(--text-muted);">Cancel</button>
      <button mat-flat-button [disabled]="saving() || form.invalid" (click)="save()"
              style="background: linear-gradient(135deg, var(--accent-purple), var(--accent-blue)) !important; color: white !important;">
        {{ saving() ? 'Starting...' : 'Start Training' }}
      </button>
    </mat-dialog-actions>
  `,
})
export class TrainingCreateDialogComponent implements OnInit {
  private fb = inject(FormBuilder);
  private studioService = inject(AIStudioService);
  private dialogRef = inject(MatDialogRef<TrainingCreateDialogComponent>);
  private toastr = inject(ToastrService);

  datasets = signal<DatasetResponse[]>([]);
  saving = signal(false);

  form = this.fb.nonNullable.group({
    dataset_id: ['', Validators.required],
    base_model: ['yolov8n.pt'],
    epochs: [50, [Validators.required, Validators.min(1)]],
    batch_size: [16, [Validators.required, Validators.min(1)]],
  });

  ngOnInit(): void {
    this.studioService.listDatasets().subscribe({
      next: (data) => this.datasets.set(data),
    });
  }

  save(): void {
    this.saving.set(true);
    const val = this.form.getRawValue();
    this.studioService.createTrainingJob({
      dataset_id: val.dataset_id,
      base_model: val.base_model,
      config: { epochs: val.epochs, batch_size: val.batch_size, imgsz: 640 },
    }).subscribe({
      next: () => { this.toastr.success('Training job started', 'Success'); this.dialogRef.close(true); },
      error: (err) => { this.saving.set(false); this.toastr.error(err.error?.detail || 'Failed', 'Error'); },
    });
  }
}
