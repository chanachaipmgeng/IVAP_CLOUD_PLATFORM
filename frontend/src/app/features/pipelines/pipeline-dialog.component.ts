import { Component, inject, OnInit, signal } from '@angular/core';
import {
  AbstractControl,
  FormArray,
  FormBuilder,
  FormGroup,
  ReactiveFormsModule,
  ValidationErrors,
  Validators,
} from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { forkJoin } from 'rxjs';
import { PipelineService } from '../../core/services/pipeline.service';
import { CameraService } from '../../core/services/camera.service';
import { AIModelService } from '../../core/services/ai-model.service';
import { AlgorithmService } from '../../core/services/algorithm.service';
import { AuthService } from '../../core/services/auth.service';
import {
  AlgorithmDefinition,
  AIModelResponse,
  CameraResponse,
  PipelineResponse,
} from '../../core/models';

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
    MatTooltipModule,
    TranslateModule,
  ],
  templateUrl: './pipeline-dialog.component.html',
  styles: `
    :host ::ng-deep .dense-field .mat-mdc-form-field-infix {
      width: 100%;
    }
  `,
})
export class PipelineDialogComponent implements OnInit {
  private fb = inject(FormBuilder);
  private dialogRef = inject(MatDialogRef<PipelineDialogComponent>);
  private pipelineService = inject(PipelineService);
  private cameraService = inject(CameraService);
  private aiModelService = inject(AIModelService);
  private algorithmService = inject(AlgorithmService);
  private authService = inject(AuthService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  data: PipelineResponse | null = inject(MAT_DIALOG_DATA);
  saving = signal(false);
  cameras = signal<CameraResponse[]>([]);
  models = signal<AIModelResponse[]>([]);
  algorithms = signal<AlgorithmDefinition[]>([]);

  private cfg(): Record<string, unknown> {
    return (this.data?.ai_config as Record<string, unknown> | null) ?? {};
  }

  form = this.fb.group({
    camera_id: [this.data?.camera_id ?? ''],
    model_id: [this.data?.model_id ?? ''],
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
    cascadeRows: this.fb.array<FormGroup>([]),
  });

  get cascadeRows(): FormArray<FormGroup> {
    return this.form.get('cascadeRows') as FormArray<FormGroup>;
  }

  ngOnInit(): void {
    if (!this.data) {
      this.form.controls.camera_id.setValidators([Validators.required]);
      this.form.controls.model_id.setValidators([Validators.required]);
    }

    forkJoin({
      me: this.authService.getMe(),
      cams: this.cameraService.list(),
      algs: this.algorithmService.list({ is_active: true }),
    }).subscribe({
      next: ({ me, cams, algs }) => {
        this.cameras.set(cams);
        this.algorithms.set(algs);
        const companyId = me.company_id ?? undefined;
        this.aiModelService.listForCompany(companyId).subscribe({
          next: (m) => this.models.set(m),
          error: (err) =>
            this.toastr.error(
              err.error?.detail || this.translate.instant('PIPELINES.DIALOG.TOAST_MODELS_FAIL'),
              this.translate.instant('PIPELINES.DIALOG.TOAST_TITLE_ERR'),
            ),
        });
      },
      error: (err) =>
        this.toastr.error(
          err.error?.detail || this.translate.instant('PIPELINES.DIALOG.TOAST_LOAD_FAIL'),
          this.translate.instant('PIPELINES.DIALOG.TOAST_TITLE_ERR'),
        ),
    });

    const modelsCfg = this.cfg()['models'];
    if (Array.isArray(modelsCfg)) {
      for (const raw of modelsCfg) {
        if (raw && typeof raw === 'object') {
          this.cascadeRows.push(this.newCascadeRow(raw as Record<string, unknown>));
        }
      }
    }
  }

  newCascadeRow(m?: Record<string, unknown>): FormGroup {
    const et = m?.['event_threshold'];
    return this.fb.group({
      algorithm_code: [String(m?.['algorithm_code'] ?? '')],
      model_type: [String(m?.['model_type'] ?? 'yolov8'), Validators.required],
      model_path: [String(m?.['model_path'] ?? '')],
      confidence: [
        m?.['confidence'] != null ? Number(m['confidence']) : 0.5,
        [Validators.min(0.01), Validators.max(1)],
      ],
      model_event_threshold: [
        et != null && et !== '' ? Number(et) : '',
        [this.optionalRange01],
      ],
      interval_frames: [m?.['interval_frames'] != null ? Number(m['interval_frames']) : ''],
      condition: [String(m?.['condition'] ?? '')],
    });
  }

  private optionalRange01(control: AbstractControl): ValidationErrors | null {
    const v = control.value;
    if (v === '' || v === null || v === undefined) return null;
    const n = Number(v);
    if (Number.isNaN(n) || n <= 0 || n > 1) return { optionalRange01: true };
    return null;
  }

  addCascadeRow(): void {
    this.cascadeRows.push(this.newCascadeRow());
  }

  removeCascadeRow(index: number): void {
    this.cascadeRows.removeAt(index);
  }

  save(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const raw = this.form.getRawValue();
    const base: Record<string, unknown> = { ...this.cfg() };

    const modelsPayload = this.cascadeRows.controls
      .map((g) => g.getRawValue() as Record<string, unknown>)
      .filter((r) => String(r['algorithm_code'] ?? '').trim())
      .map((r) => {
        const obj: Record<string, unknown> = {
          algorithm_code: String(r['algorithm_code']).trim(),
          model_type: String(r['model_type'] ?? 'yolov8'),
          confidence: Number(r['confidence'] ?? 0.5),
        };
        const mp = r['model_path'];
        if (mp !== null && mp !== undefined && String(mp).trim() !== '') {
          obj['model_path'] = String(mp).trim();
        }
        const iv = r['interval_frames'];
        if (iv !== '' && iv !== null && iv !== undefined) {
          const n = Math.round(Number(iv));
          if (n > 0) obj['interval_frames'] = n;
        }
        const met = r['model_event_threshold'];
        if (met !== '' && met !== null && met !== undefined) {
          const n = Number(met);
          if (!Number.isNaN(n)) obj['event_threshold'] = n;
        }
        const cond = r['condition'];
        if (cond !== null && cond !== undefined && String(cond).trim() !== '') {
          obj['condition'] = String(cond).trim();
        }
        return obj;
      });

    if (modelsPayload.length) {
      base['models'] = modelsPayload;
    } else {
      delete base['models'];
    }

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
      : this.pipelineService.create({
          camera_id: String(raw.camera_id),
          model_id: String(raw.model_id),
          ai_config: aiConfig,
        });

    obs.subscribe({
      next: (result) => {
        this.toastr.success(
          this.translate.instant('PIPELINES.DIALOG.TOAST_SAVED'),
          this.translate.instant('PIPELINES.DIALOG.TOAST_TITLE_OK'),
        );
        this.dialogRef.close(result);
      },
      error: (err) => {
        this.saving.set(false);
        this.toastr.error(
          err.error?.detail || this.translate.instant('PIPELINES.DIALOG.TOAST_ERR_FALLBACK'),
          this.translate.instant('PIPELINES.DIALOG.TOAST_TITLE_ERR'),
        );
      },
    });
  }
}
