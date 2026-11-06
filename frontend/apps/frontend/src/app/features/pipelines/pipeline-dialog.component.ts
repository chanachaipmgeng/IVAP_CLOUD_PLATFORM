import { CommonModule } from '@angular/common';
import {
  AfterViewInit,
  Component,
  DestroyRef,
  inject,
  OnInit,
  signal,
  ViewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormArray, FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatStepper, MatStepperModule } from '@angular/material/stepper';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { catchError, forkJoin, of } from 'rxjs';
import { PipelineService } from '@app/core/services/pipeline.service';
import { CameraService } from '@app/core/services/camera.service';
import { AIModelService } from '@app/core/services/ai-model.service';
import { AlgorithmService } from '@app/core/services/algorithm.service';
import { AuthService } from '@app/core/services/auth.service';
import { SettingService } from '@app/core/services/setting.service';
import { AlertSoundService } from '@app/core/services/alert-sound.service';
import { AlgorithmDefinition, AIModelResponse, CameraResponse, PipelineResponse } from '@app/core/models';
import { DecisionFlowComponent, DecisionFlowInput } from './decision-flow.component';
import {
  buildDecisionFlowSnapshot,
  createPipelineDialogForm,
  loadAnnotationRowsInto,
  loadInitialPolygon,
  newCascadeRow,
  normalizePipelineDialogData,
  PipelineDialogData,
} from './pipeline-dialog-form.util';
import { buildPipelineAiConfig } from './pipeline-dialog-save.mapper';
import { PipelineStreamStepComponent } from './pipeline-stream-step/pipeline-stream-step.component';
import { PipelineCascadeStepComponent } from './pipeline-cascade-step/pipeline-cascade-step.component';
import { PipelineAdvancedStepComponent } from './pipeline-advanced-step/pipeline-advanced-step.component';
import { PipelineStepNavComponent } from './pipeline-step-nav/pipeline-step-nav.component';

export type { PipelineDialogData };

@Component({
  selector: 'app-pipeline-dialog',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    CommonModule,
    ReactiveFormsModule,
    MatDialogModule,
    MatButtonModule,
    MatIconModule,
    MatStepperModule,
    TranslateModule,
    DecisionFlowComponent,
    PipelineStepNavComponent,
    PipelineStreamStepComponent,
    PipelineCascadeStepComponent,
    PipelineAdvancedStepComponent,
  ],
  templateUrl: './pipeline-dialog.component.html',
  styleUrl: './pipeline-dialog.component.scss',
})
export class PipelineDialogComponent implements OnInit, AfterViewInit {
  private fb = inject(FormBuilder);
  private destroyRef = inject(DestroyRef);
  private dialogRef = inject(MatDialogRef<PipelineDialogComponent>);
  private pipelineService = inject(PipelineService);
  private cameraService = inject(CameraService);
  private aiModelService = inject(AIModelService);
  private algorithmService = inject(AlgorithmService);
  private authService = inject(AuthService);
  private settingService = inject(SettingService);
  private alertSound = inject(AlertSoundService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  private readonly _dialogPayload = normalizePipelineDialogData(
    inject(MAT_DIALOG_DATA) as PipelineDialogData,
  );

  data: PipelineResponse | null = this._dialogPayload.data;
  readonly focusRoiAfterOpen = this._dialogPayload.focusRoiAfterOpen;
  private readonly defaultCameraIdForCreate = this._dialogPayload.defaultCameraIdForCreate;
  private readonly prefillAlgorithmCode = this._dialogPayload.prefillAlgorithmCode;

  saving = signal(false);
  currentStepIndex = signal(0);
  streamCameraId = signal<string | null>(this.data?.camera_id ?? null);

  readonly stepNavMeta = [
    { icon: 'videocam', color: 'var(--accent-cyan)', bg: 'rgba(6, 182, 212, 0.2)' },
    { icon: 'hub', color: '#c4b5fd', bg: 'rgba(139, 92, 246, 0.2)' },
    { icon: 'tune', color: 'var(--accent-orange)', bg: 'rgba(245, 158, 11, 0.2)' },
  ] as const;

  cameras = signal<CameraResponse[]>([]);
  models = signal<AIModelResponse[]>([]);
  algorithms = signal<AlgorithmDefinition[]>([]);
  defaultCompanyInferenceConfidence = signal<number | null>(null);

  @ViewChild('pipelineStepper') pipelineStepper?: MatStepper;

  roiPolygonPoints = signal<{ x: number; y: number }[]>(
    loadInitialPolygon(this.cfg()),
  );

  readonly decisionFlowSnapshot = signal<DecisionFlowInput>({
    inferenceConfidence: 0.5,
    eventThreshold: 0.5,
    cascade: [],
    eventLabelMode: 'any',
    eventLabels: [],
    notifyEnabled: false,
  });

  form = createPipelineDialogForm(this.fb, this.data, this.cfg());

  get streamGroup(): FormGroup {
    return this.form.get('stream') as FormGroup;
  }

  get detectionGroup(): FormGroup {
    return this.form.get('detection') as FormGroup;
  }

  get advancedGroup(): FormGroup {
    return this.form.get('advanced') as FormGroup;
  }

  get cascadeRows(): FormArray<FormGroup> {
    return this.detectionGroup.get('cascadeRows') as FormArray<FormGroup>;
  }

  private cfg(): Record<string, unknown> {
    return (this.data?.ai_config as Record<string, unknown> | null) ?? {};
  }

  refreshDecisionFlow(): void {
    this.decisionFlowSnapshot.set(
      buildDecisionFlowSnapshot(this.streamGroup, this.cascadeRows, this.advancedGroup),
    );
  }

  ngOnInit(): void {
    if (!this.data) {
      this.streamGroup.controls['camera_id'].setValidators([Validators.required]);
      this.streamGroup.controls['model_id'].setValidators([Validators.required]);
      if (this.defaultCameraIdForCreate) {
        this.streamGroup.patchValue({ camera_id: this.defaultCameraIdForCreate });
        this.streamCameraId.set(this.defaultCameraIdForCreate);
      }
    }

    forkJoin({
      me: this.authService.getMe(),
      cams: this.cameraService.list(),
      algs: this.algorithmService.list({ is_active: true }),
      companySettings: this.settingService.get().pipe(catchError(() => of(null))),
    }).subscribe({
      next: ({ me, cams, algs, companySettings }) => {
        this.cameras.set(cams);
        this.algorithms.set(algs);

        if (!this.data && this.prefillAlgorithmCode && this.cascadeRows.length === 0) {
          const algo = (algs || []).find((a) => a.code === this.prefillAlgorithmCode);
          if (algo) {
            this.cascadeRows.push(
              newCascadeRow(this.fb, {
                algorithm_code: algo.code,
                model_type: algo.model_type,
                confidence: 0.5,
                enabled: true,
              } as Record<string, unknown>),
            );
            this.toastr.info(
              this.translate.instant('PIPELINES.DIALOG.APPLIED_FROM_STORE', { name: algo.name }),
            );
          }
        }

        const cfg = companySettings?.ai_default_config as Record<string, unknown> | null | undefined;
        const raw = cfg?.['confidence_threshold'];
        if (typeof raw === 'number' && Number.isFinite(raw)) {
          this.defaultCompanyInferenceConfidence.set(raw);
        } else if (raw != null) {
          const n = Number(raw);
          if (!Number.isNaN(n)) this.defaultCompanyInferenceConfidence.set(n);
        }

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
          this.cascadeRows.push(newCascadeRow(this.fb, raw as Record<string, unknown>));
        }
      }
    }

    loadAnnotationRowsInto(
      this.fb,
      this.advancedGroup.get('annotationMapRows') as FormArray<FormGroup>,
      this.cfg(),
    );

    this.streamGroup.controls['camera_id'].valueChanges
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((id) => this.streamCameraId.set(id ?? null));

    this.form.valueChanges
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.refreshDecisionFlow());
    this.refreshDecisionFlow();
  }

  ngAfterViewInit(): void {
    if (this.focusRoiAfterOpen) {
      setTimeout(() => {
        if (this.pipelineStepper) {
          this.pipelineStepper.selectedIndex = 2;
          this.currentStepIndex.set(2);
        }
        const el =
          typeof document !== 'undefined' ? document.getElementById('pipeline-roi-section') : null;
        el?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        if (!this.advancedGroup.controls['roi_enabled'].value) {
          this.advancedGroup.patchValue({ roi_enabled: true });
        }
      }, 350);
    }
  }

  onStepperSelectionChange(ev: { selectedIndex: number }): void {
    this.currentStepIndex.set(ev.selectedIndex);
  }

  canNavigateToStep(index: number): boolean {
    if (index <= 0) return true;
    if (index === 1 || index === 2) return this.streamGroup.valid;
    return false;
  }

  isStepDone(index: number): boolean {
    return this.currentStepIndex() > index;
  }

  goToStep(index: number): void {
    if (!this.canNavigateToStep(index)) {
      if (index >= 1) {
        this.streamGroup.markAllAsTouched();
        this.toastr.warning(
          this.translate.instant('PIPELINES.STEPPER.STEP1_INCOMPLETE'),
          this.translate.instant('PIPELINES.DIALOG.TOAST_TITLE_ERR'),
        );
      }
      return;
    }
    const stepper = this.pipelineStepper;
    if (!stepper) return;
    stepper.selectedIndex = index;
    this.currentStepIndex.set(index);
  }

  save(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      this.toastr.warning(
        this.translate.instant('PIPELINES.DIALOG.FORM_INVALID'),
        this.translate.instant('PIPELINES.DIALOG.TOAST_TITLE_ERR'),
      );
      return;
    }
    this.saving.set(true);

    const nested = this.form.getRawValue() as {
      stream: Record<string, unknown>;
      advanced: Record<string, unknown>;
    };
    const raw = {
      ...nested.stream,
      ...nested.advanced,
    } as Record<string, unknown>;

    const cascadeRowValues = this.cascadeRows.controls.map(
      (g) => g.getRawValue() as Record<string, unknown>,
    );
    const annotationRows = (
      this.advancedGroup.get('annotationMapRows') as FormArray<FormGroup>
    ).controls.map(
      (c) =>
        c.getRawValue() as {
          map: string;
          key: string;
          b: string | number;
          g: string | number;
          r: string | number;
          displayLabel: string;
        },
    );

    const built = buildPipelineAiConfig({
      existingCfg: this.cfg(),
      raw,
      cascadeRows: cascadeRowValues,
      annotationRows,
      roiPolygonPoints: this.roiPolygonPoints(),
    });

    if (built.validationErrorKey) {
      this.saving.set(false);
      this.toastr.warning(
        this.translate.instant(built.validationErrorKey),
        this.translate.instant('PIPELINES.DIALOG.TOAST_TITLE_ERR'),
      );
      return;
    }

    const pipelineName = String(raw['name'] ?? '').trim();
    const namePayload = pipelineName ? { name: pipelineName } : {};

    const obs = this.data
      ? this.pipelineService.update(this.data.id, { ai_config: built.aiConfig, ...namePayload })
      : this.pipelineService.create({
          camera_id: String(raw['camera_id']),
          model_id: String(raw['model_id']),
          ai_config: built.aiConfig,
          ...namePayload,
        });

    obs.subscribe({
      next: (result) => {
        this.alertSound.setPipelineOverride(result);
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
