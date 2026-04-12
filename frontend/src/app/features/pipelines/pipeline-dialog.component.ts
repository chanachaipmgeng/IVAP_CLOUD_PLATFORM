import { Component, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatExpansionModule } from '@angular/material/expansion';
import { ToastrService } from 'ngx-toastr';
import { PipelineService } from '../../core/services/pipeline.service';
import { CameraService } from '../../core/services/camera.service';
import { AIModelService } from '../../core/services/ai-model.service';
import { PipelineResponse, CameraResponse, AIModelResponse } from '../../core/models';

@Component({
  selector: 'app-pipeline-dialog',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatIconModule,
    MatExpansionModule,
  ],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">{{ data ? 'Edit Pipeline' : 'Create Pipeline' }}</h2>
    <mat-dialog-content>
      <form [formGroup]="form" class="flex flex-col gap-4 mt-2">
        @if (!data) {
          <label class="block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">Camera</label>
          <mat-form-field appearance="outline">
            <mat-select formControlName="camera_id" placeholder="Select camera">
              @for (cam of cameras(); track cam.id) {
                <mat-option [value]="cam.id">{{ cam.name }} ({{ cam.stream_url }})</mat-option>
              }
            </mat-select>
          </mat-form-field>

          <label class="block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">AI Model</label>
          <mat-form-field appearance="outline">
            <mat-select formControlName="model_id" placeholder="Select AI model">
              @for (m of models(); track m.id) {
                <mat-option [value]="m.id">{{ m.name }} ({{ m.model_type }})</mat-option>
              }
            </mat-select>
          </mat-form-field>
        }

        <label class="block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">Confidence Threshold</label>
        <mat-form-field appearance="outline">
          <input matInput type="number" formControlName="confidence_threshold" min="0" max="1" step="0.05">
          <span matSuffix class="text-xs pr-2" style="color: var(--text-muted);">0.0 - 1.0</span>
        </mat-form-field>

        <label class="block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">Target FPS</label>
        <mat-form-field appearance="outline">
          <input matInput type="number" formControlName="target_fps" min="1" max="60" step="1">
        </mat-form-field>

        <mat-expansion-panel class="!bg-transparent" style="box-shadow: none; border: 1px solid var(--border-color); border-radius: 12px;">
          <mat-expansion-panel-header>
            <mat-panel-title style="color: var(--text-secondary); font-size: 0.75rem; font-weight: 600;">
              Face &amp; event alerting (worker <code class="text-xs">ai_config</code>)
            </mat-panel-title>
          </mat-expansion-panel-header>
          <div class="flex flex-col gap-4 pt-1">
            <p class="text-xs" style="color: var(--text-muted);">
              Controls <code class="text-[10px]">should_trigger_event</code> and per-identity cooldown in the inference worker.
              Other keys in <code class="text-[10px]">ai_config</code> (e.g. <code class="text-[10px]">models</code>[]) are preserved when you save.
            </p>
            <mat-form-field appearance="outline">
              <mat-label>Face alert mode</mat-label>
              <mat-select formControlName="face_alert_mode">
                <mat-option value="all">All face detections above threshold</mat-option>
                <mat-option value="unknown_only">Unknown faces only</mat-option>
                <mat-option value="known_only">Known (matched) faces only</mat-option>
              </mat-select>
            </mat-form-field>
            <mat-form-field appearance="outline">
              <mat-label>Event threshold (detection confidence)</mat-label>
              <input matInput type="number" formControlName="event_threshold" min="0" max="1" step="0.05">
              <span matSuffix class="text-xs pr-2" style="color: var(--text-muted);">vs worker default 0.5</span>
            </mat-form-field>
            <mat-form-field appearance="outline">
              <mat-label>Face match threshold</mat-label>
              <input matInput type="number" formControlName="face_threshold" min="0" max="1" step="0.05">
              <span matSuffix class="text-xs pr-2" style="color: var(--text-muted);">pgvector similarity; default 0.6</span>
            </mat-form-field>
            <mat-form-field appearance="outline">
              <mat-label>Event cooldown (seconds)</mat-label>
              <input matInput type="number" formControlName="event_cooldown_seconds" min="1" max="86400" step="1">
              <span matSuffix class="text-xs pr-2" style="color: var(--text-muted);">per identity; default 30</span>
            </mat-form-field>
          </div>
        </mat-expansion-panel>
      </form>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button mat-dialog-close style="color: var(--text-muted);">Cancel</button>
      <button mat-flat-button (click)="save()" [disabled]="form.invalid || saving()" class="!rounded-xl"
              style="background: linear-gradient(135deg, var(--accent-cyan), var(--accent-blue)) !important; color: white !important;">
        {{ saving() ? 'Saving...' : 'Save' }}
      </button>
    </mat-dialog-actions>
  `,
})
export class PipelineDialogComponent implements OnInit {
  private fb = inject(FormBuilder);
  private dialogRef = inject(MatDialogRef<PipelineDialogComponent>);
  private pipelineService = inject(PipelineService);
  private cameraService = inject(CameraService);
  private aiModelService = inject(AIModelService);
  private toastr = inject(ToastrService);
  data: PipelineResponse | null = inject(MAT_DIALOG_DATA);
  saving = signal(false);
  cameras = signal<CameraResponse[]>([]);
  models = signal<AIModelResponse[]>([]);

  private cfg(): Record<string, unknown> {
    return (this.data?.ai_config as Record<string, unknown> | null) ?? {};
  }

  form = this.fb.nonNullable.group({
    camera_id: [this.data?.camera_id ?? '', Validators.required],
    model_id: [this.data?.model_id ?? '', Validators.required],
    confidence_threshold: [Number(this.cfg()['confidence_threshold']) || 0.5],
    target_fps: [Number(this.cfg()['target_fps']) || 15],
    face_alert_mode: [
      (['all', 'unknown_only', 'known_only'].includes(String(this.cfg()['face_alert_mode']))
        ? String(this.cfg()['face_alert_mode'])
        : 'all') as 'all' | 'unknown_only' | 'known_only',
    ],
    event_threshold: [this.cfg()['event_threshold'] != null ? Number(this.cfg()['event_threshold']) : 0.5],
    face_threshold: [this.cfg()['face_threshold'] != null ? Number(this.cfg()['face_threshold']) : 0.6],
    event_cooldown_seconds: [
      this.cfg()['event_cooldown_seconds'] != null ? Number(this.cfg()['event_cooldown_seconds']) : 30,
    ],
  });

  ngOnInit(): void {
    this.cameraService.list().subscribe({ next: (c) => this.cameras.set(c) });
    this.aiModelService.list().subscribe({ next: (m) => this.models.set(m) });
  }

  save(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const raw = this.form.getRawValue();
    const base = { ...this.cfg() };
    const aiConfig: Record<string, unknown> = {
      ...base,
      confidence_threshold: raw.confidence_threshold,
      target_fps: raw.target_fps,
      face_alert_mode: raw.face_alert_mode,
      event_threshold: raw.event_threshold,
      face_threshold: raw.face_threshold,
      event_cooldown_seconds: raw.event_cooldown_seconds,
    };

    const obs = this.data
      ? this.pipelineService.update(this.data.id, { ai_config: aiConfig })
      : this.pipelineService.create({ camera_id: raw.camera_id, model_id: raw.model_id, ai_config: aiConfig });

    obs.subscribe({
      next: (result) => { this.toastr.success('Pipeline saved', 'Success'); this.dialogRef.close(result); },
      error: (err) => { this.saving.set(false); this.toastr.error(err.error?.detail || 'Failed', 'Error'); },
    });
  }
}
