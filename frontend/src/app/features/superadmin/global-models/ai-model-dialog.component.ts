import { Component, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatDialogRef, MAT_DIALOG_DATA, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { ToastrService } from 'ngx-toastr';
import { AIModelService } from '../../../core/services/ai-model.service';
import { AIModelResponse, AIModelStatsResponse } from '../../../core/models';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';

@Component({
  selector: 'app-ai-model-dialog',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatSlideToggleModule,
    MatProgressSpinnerModule,
  ],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">{{ data ? 'Edit AI Model' : 'Upload AI Model' }}</h2>
    <mat-dialog-content>
      <form [formGroup]="form" class="flex flex-col gap-4 mt-2">
        <mat-form-field appearance="outline">
          <mat-label>Model Name</mat-label>
          <input matInput formControlName="name" />
        </mat-form-field>
        @if (!data) {
          <mat-form-field appearance="outline">
            <mat-label>Model Type</mat-label>
            <mat-select formControlName="model_type">
              <mat-option value="yolov8">YOLOv8</mat-option>
              <mat-option value="insightface">InsightFace</mat-option>
              <mat-option value="custom">Custom</mat-option>
            </mat-select>
          </mat-form-field>
        }
        <mat-form-field appearance="outline">
          <mat-label>File Path</mat-label>
          <input matInput formControlName="file_path" placeholder="/models/model.pt" />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Version</mat-label>
          <input matInput formControlName="version" placeholder="1.0.0" />
        </mat-form-field>
        @if (data) {
          <mat-slide-toggle formControlName="is_active" color="primary">Active</mat-slide-toggle>
        }
      </form>
      @if (data) {
        <div class="mt-4 pt-4 border-t border-gray-800 space-y-3">
          <h3 class="text-xs font-semibold uppercase tracking-wider m-0" style="color: var(--text-muted);">
            Usage stats (30 days)
          </h3>
          @if (statsLoading()) {
            <mat-spinner diameter="28" />
          } @else if (stats()) {
            <p class="text-sm m-0" style="color: var(--text-primary);">
              <strong>{{ stats()!.total_events }}</strong> events
              @if (stats()!.avg_confidence != null) {
                <span class="opacity-80"> · avg confidence {{ (stats()!.avg_confidence! * 100).toFixed(0) }}%</span>
              }
            </p>
            @if (stats()!.top_event_types.length) {
              <div class="text-xs space-y-1" style="color: var(--text-secondary);">
                <p class="m-0 font-medium" style="color: var(--text-muted);">Top event types</p>
                <ul class="m-0 pl-4 list-disc">
                  @for (t of stats()!.top_event_types; track t.event_type) {
                    <li>{{ t.event_type }} — {{ t.count }}</li>
                  }
                </ul>
              </div>
            }
          }
        </div>
      }
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button mat-dialog-close style="color: var(--text-muted);">Cancel</button>
      <button mat-flat-button [disabled]="saving() || form.invalid" (click)="save()"
              style="background: linear-gradient(135deg, var(--accent-purple), var(--accent-blue)) !important; color: white !important;">
        {{ saving() ? 'Saving...' : 'Save' }}
      </button>
    </mat-dialog-actions>
  `,
})
export class AIModelDialogComponent implements OnInit {
  private fb = inject(FormBuilder);
  private aiModelService = inject(AIModelService);
  private dialogRef = inject(MatDialogRef<AIModelDialogComponent>);
  private toastr = inject(ToastrService);
  data: AIModelResponse | null = inject(MAT_DIALOG_DATA);
  saving = signal(false);
  stats = signal<AIModelStatsResponse | null>(null);
  statsLoading = signal(false);

  ngOnInit(): void {
    if (!this.data) return;
    this.statsLoading.set(true);
    this.aiModelService.getStats(this.data.id, this.data.company_id, 30).subscribe({
      next: (s) => {
        this.stats.set(s);
        this.statsLoading.set(false);
      },
      error: () => {
        this.statsLoading.set(false);
      },
    });
  }

  form = this.fb.nonNullable.group({
    name: [this.data?.name ?? '', Validators.required],
    model_type: [this.data?.model_type ?? 'yolov8', Validators.required],
    file_path: [this.data?.file_path ?? ''],
    version: [this.data?.version ?? ''],
    is_active: [this.data?.is_active ?? true],
  });

  save(): void {
    this.saving.set(true);
    const val = this.form.getRawValue();

    const obs = this.data
      ? this.aiModelService.update(this.data.id, { name: val.name, file_path: val.file_path || undefined, version: val.version || undefined, is_active: val.is_active })
      : this.aiModelService.create({ name: val.name, model_type: val.model_type, file_path: val.file_path || undefined, version: val.version || undefined, company_id: '' });

    obs.subscribe({
      next: () => { this.toastr.success(this.data ? 'Model updated' : 'Model created', 'Success'); this.dialogRef.close(true); },
      error: (err) => { this.saving.set(false); this.toastr.error(err.error?.detail || 'Failed to save model', 'Error'); },
    });
  }
}
