import { CommonModule } from '@angular/common';
import {
  AfterViewInit,
  Component,
  DestroyRef,
  ElementRef,
  HostListener,
  inject,
  OnInit,
  signal,
  ViewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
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
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatStepper, MatStepperModule } from '@angular/material/stepper';
import { MatSliderModule } from '@angular/material/slider';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { catchError, forkJoin, of } from 'rxjs';
import { PipelineService } from '../../core/services/pipeline.service';
import { CameraService } from '../../core/services/camera.service';
import { AIModelService } from '../../core/services/ai-model.service';
import { AlgorithmService } from '../../core/services/algorithm.service';
import { AuthService } from '../../core/services/auth.service';
import { SettingService } from '../../core/services/setting.service';
import {
  AlgorithmDefinition,
  AIModelResponse,
  CameraResponse,
  PipelineResponse,
} from '../../core/models';

/** Dialog data: existing pipeline row, or wrapped payload for ROI shortcut / preselected camera. */
export type PipelineDialogData =
  | PipelineResponse
  | null
  | {
      pipeline: PipelineResponse | null;
      focusRoi?: boolean;
      defaultCameraId?: string | null;
    };

function normalizePipelineDialogData(raw: PipelineDialogData): {
  data: PipelineResponse | null;
  focusRoiAfterOpen: boolean;
  defaultCameraIdForCreate: string | null;
} {
  if (raw != null && typeof raw === 'object' && 'pipeline' in raw) {
    const o = raw as {
      pipeline: PipelineResponse | null;
      focusRoi?: boolean;
      defaultCameraId?: string | null;
    };
    return {
      data: o.pipeline ?? null,
      focusRoiAfterOpen: !!o.focusRoi,
      defaultCameraIdForCreate: o.defaultCameraId?.trim() || null,
    };
  }
  return {
    data: raw as PipelineResponse | null,
    focusRoiAfterOpen: false,
    defaultCameraIdForCreate: null,
  };
}

/** Parse normalized ROI scalar from control; empty → NaN (matches save() Number coercion). */
function _parseRoiScalar(ctrl: AbstractControl | null): number {
  if (!ctrl) return Number.NaN;
  const v = ctrl.value;
  if (v === '' || v === null || v === undefined) return Number.NaN;
  if (typeof v === 'number') return v;
  const n = Number(String(v).trim().replace(',', '.'));
  return n;
}

/**
 * Cross-field ROI rectangle rules aligned with ``validate_pipeline_ai_config`` / ``_validate_roi_config``:
 * when ROI is on and shape is rect, x,y,w,h must be numbers in [0,1], w and h strictly positive,
 * and x+w ≤ 1, y+h ≤ 1 (same epsilon spirit as API).
 */
function advancedRoiRectCrossValidator(group: AbstractControl): ValidationErrors | null {
  const g = group as FormGroup;
  if (!g.get('roi_enabled')?.value || g.get('roi_kind')?.value !== 'rect') {
    return null;
  }
  const x = _parseRoiScalar(g.get('roi_x'));
  const y = _parseRoiScalar(g.get('roi_y'));
  const w = _parseRoiScalar(g.get('roi_w'));
  const h = _parseRoiScalar(g.get('roi_h'));
  if ([x, y, w, h].some((n) => Number.isNaN(n))) {
    return { roiRectNan: true };
  }
  const eps = 1e-9;
  if (x < -eps || x > 1 + eps || y < -eps || y > 1 + eps || w < -eps || w > 1 + eps || h < -eps || h > 1 + eps) {
    return { roiRectComponentRange: true };
  }
  if (w <= 0 || h <= 0) {
    return { roiRectSize: true };
  }
  if (x + w > 1 + 1e-6 || y + h > 1 + 1e-6) {
    return { roiRectOverflow: true };
  }
  return null;
}

@Component({
  selector: 'app-pipeline-dialog',
  standalone: true,
  imports: [
    CommonModule,
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatIconModule,
    MatTooltipModule,
    MatSlideToggleModule,
    MatCheckboxModule,
    MatButtonToggleModule,
    MatStepperModule,
    MatSliderModule,
    TranslateModule,
  ],
  templateUrl: './pipeline-dialog.component.html',
  styles: `
    :host ::ng-deep .dense-field .mat-mdc-form-field-infix {
      width: 100%;
    }
    :host ::ng-deep .pipeline-vertical-stepper.mat-stepper-vertical {
      background: transparent;
    }
    :host ::ng-deep .pipeline-vertical-stepper .mat-step-header {
      padding: 0.5rem 0;
    }
    :host ::ng-deep .pipeline-vertical-stepper .mat-stepper-vertical-line::before {
      border-color: rgba(148, 163, 184, 0.25);
    }
  `,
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
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private readonly _dialogPayload = normalizePipelineDialogData(
    inject(MAT_DIALOG_DATA) as PipelineDialogData,
  );
  data: PipelineResponse | null = this._dialogPayload.data;
  /** Exposed for template (accordion + ROI deep-link). */
  readonly focusRoiAfterOpen = this._dialogPayload.focusRoiAfterOpen;
  private readonly defaultCameraIdForCreate = this._dialogPayload.defaultCameraIdForCreate;
  saving = signal(false);
  cameras = signal<CameraResponse[]>([]);
  models = signal<AIModelResponse[]>([]);
  algorithms = signal<AlgorithmDefinition[]>([]);
  /** From Settings → company AI defaults (`ai_default_config.confidence_threshold`). */
  defaultCompanyInferenceConfidence = signal<number | null>(null);

  @ViewChild('roiCanvasWrap') roiCanvasWrapRef?: ElementRef<HTMLDivElement>;
  @ViewChild('roiCanvas') roiCanvasRef?: ElementRef<HTMLCanvasElement>;
  @ViewChild('pipelineStepper') pipelineStepper?: MatStepper;

  /** Normalized vertices (0–1) for ``ai_config.roi_polygon``; max 32 (API limit). */
  roiPolygonPoints = signal<{ x: number; y: number }[]>(this._loadInitialPolygon());

  private cfg(): Record<string, unknown> {
    return (this.data?.ai_config as Record<string, unknown> | null) ?? {};
  }

  readonly formatConfidencePercent = (v: number): string =>
    `${Math.round((Number.isFinite(v) ? v : 0) * 100)}%`;

  /** Nested groups for linear ``mat-stepper`` (``[stepControl]`` per step). */
  form = this.fb.group({
    stream: this.fb.group({
      camera_id: [this.data?.camera_id ?? ''],
      model_id: [this.data?.model_id ?? ''],
      confidence_threshold: [Number(this.cfg()['confidence_threshold']) || 0.5],
      target_fps: [Number(this.cfg()['target_fps']) || 15],
    }),
    detection: this.fb.group({
      cascadeRows: this.fb.array<FormGroup>([]),
    }),
    advanced: this.fb.group(
      {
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
        event_label_mode: [this._initialEventLabelMode()],
        event_labels_text: [this._eventLabelsTextFromCfg()],
        record_snapshot: [this._eventMediaFlag('record_snapshot', true)],
        record_clip: [this._eventMediaFlag('record_clip', true)],
        notify_enabled: [this._initialNotifyEnabled()],
        notify_for_event_types_text: [this._initialNotifyForEventTypesText()],
        notify_ch_line: [this._initialNotifyChannel('line')],
        notify_ch_webhook: [this._initialNotifyChannel('webhook')],
        notify_ch_email: [this._initialNotifyChannel('email')],
        notify_ch_telegram: [this._initialNotifyChannel('telegram')],
        notify_ch_discord: [this._initialNotifyChannel('discord')],
        annotationMapRows: this.fb.array<FormGroup>([]),
        roi_enabled: [this._hasAnyRoi()],
        roi_kind: [this._initialRoiKind()],
        roi_x: [this._roiRectVal('x', 0)],
        roi_y: [this._roiRectVal('y', 0)],
        roi_w: [this._roiRectVal('w', 1)],
        roi_h: [this._roiRectVal('h', 1)],
        schedule_enabled: [this._cfgSchedule('enabled', false)],
        schedule_days: [this._cfgSchedule('days', ['Mon', 'Tue', 'Wed', 'Thu', 'Fri'])],
        schedule_time_start: [this._cfgSchedule('time_start', '00:00')],
        schedule_time_end: [this._cfgSchedule('time_end', '23:59')],
      },
      { validators: [advancedRoiRectCrossValidator] },
    ),
  });

  get streamGroup(): FormGroup {
    return this.form.get('stream') as FormGroup;
  }

  get detectionGroup(): FormGroup {
    return this.form.get('detection') as FormGroup;
  }

  get advancedGroup(): FormGroup {
    return this.form.get('advanced') as FormGroup;
  }

  get annotationMapRows(): FormArray<FormGroup> {
    return this.advancedGroup.get('annotationMapRows') as FormArray<FormGroup>;
  }

  private _cfgSchedule(key: string, fallback: any): any {
    const s = this.cfg()['schedule'] as Record<string, unknown> | undefined;
    if (s && s[key] !== undefined) return s[key];
    return fallback;
  }

  private _loadInitialPolygon(): { x: number; y: number }[] {
    const p = this.cfg()['roi_polygon'];
    if (!Array.isArray(p)) return [];
    const out: { x: number; y: number }[] = [];
    for (const item of p) {
      if (item && typeof item === 'object') {
        const o = item as Record<string, unknown>;
        const x = Number(o['x']);
        const y = Number(o['y']);
        if (!Number.isNaN(x) && !Number.isNaN(y)) {
          out.push({ x, y });
        }
      }
    }
    return out;
  }

  private _hasRoiRect(): boolean {
    const r = this.cfg()['roi_rect'];
    return r != null && typeof r === 'object';
  }

  private _hasAnyRoi(): boolean {
    return this._loadInitialPolygon().length >= 3 || this._hasRoiRect();
  }

  private _initialRoiKind(): 'rect' | 'polygon' {
    return this._loadInitialPolygon().length >= 3 ? 'polygon' : 'rect';
  }

  private _roiRectVal(key: string, fallback: number): number {
    const r = this.cfg()['roi_rect'] as Record<string, unknown> | undefined;
    if (r && typeof r[key] === 'number') return Number(r[key]);
    if (r && r[key] != null && !Number.isNaN(Number(r[key]))) return Number(r[key]);
    return fallback;
  }

  private _initialEventLabelMode(): 'any' | 'include' | 'exclude' {
    const m = String(this.cfg()['event_label_mode'] ?? 'any').toLowerCase();
    if (m === 'include' || m === 'exclude' || m === 'any') {
      return m;
    }
    return 'any';
  }

  private _eventLabelsTextFromCfg(): string {
    const raw = this.cfg()['event_labels'];
    if (!Array.isArray(raw)) return '';
    return raw
      .map((s) => String(s).trim())
      .filter(Boolean)
      .join('\n');
  }

  /** Split like backend: newlines or commas, max 50, trim. */
  private _parseEventLabelsText(s: string): string[] {
    return s
      .split(/[\n,]+/)
      .map((t) => t.trim())
      .filter(Boolean)
      .slice(0, 50);
  }

  private _eventMediaFlag(
    k: 'record_snapshot' | 'record_clip',
    whenMissing: boolean,
  ): boolean {
    const em = this.cfg()['event_media'] as Record<string, unknown> | undefined;
    if (!em || typeof em !== 'object' || em[k] === undefined) {
      return whenMissing;
    }
    return em[k] !== false;
  }

  private _initialNotifyEnabled(): boolean {
    const n = this.cfg()['notify'] as { enabled?: boolean } | null | undefined;
    if (n == null) return true;
    return n.enabled !== false;
  }

  private _initialNotifyForEventTypesText(): string {
    const n = this.cfg()['notify'] as { for_event_types?: string[] } | null | undefined;
    const t = n?.['for_event_types'];
    if (!Array.isArray(t) || t.length === 0) {
      return '';
    }
    return t.map((x) => String(x).trim()).filter(Boolean).join('\n');
  }

  private _initialNotifyChannel(
    ch: 'line' | 'webhook' | 'email' | 'telegram' | 'discord',
  ): boolean {
    const n = this.cfg()['notify'] as
      | { channel_subset?: string[] }
      | null
      | undefined;
    if (!n || n['channel_subset'] === undefined) {
      return true;
    }
    const cs = n['channel_subset'] as string[];
    if (!Array.isArray(cs) || cs.length === 0) {
      return false;
    }
    return cs
      .map((c) => String(c).toLowerCase().trim())
      .includes(ch);
  }

  private _parseEventTypesText(s: string): string[] {
    return s
      .split(/[\n,]+/)
      .map((t) => t.trim())
      .filter(Boolean)
      .slice(0, 50);
  }

  newAnnotationRow(m?: {
    map: 'by_label' | 'by_code';
    key: string;
    b: number;
    g: number;
    r: number;
    label: string;
  }): FormGroup {
    return this.fb.group({
      map: [m?.map === 'by_code' ? 'by_code' : 'by_label', Validators.required],
      key: [m?.key ?? ''],
      b: [m?.b ?? 0, [Validators.min(0), Validators.max(255)]],
      g: [m?.g ?? 0, [Validators.min(0), Validators.max(255)]],
      r: [m?.r ?? 255, [Validators.min(0), Validators.max(255)]],
      displayLabel: [m?.label ?? ''],
    });
  }

  addAnnotationRow(): void {
    this.annotationMapRows.push(this.newAnnotationRow());
  }

  removeAnnotationRow(i: number): void {
    this.annotationMapRows.removeAt(i);
    if (this.annotationMapRows.length === 0) {
      this.annotationMapRows.push(this.newAnnotationRow());
    }
  }

  private _loadAnnotationRows(): void {
    const a = this.cfg()['annotation_style'] as Record<string, unknown> | undefined;
    if (!a || typeof a !== 'object') {
      this.annotationMapRows.push(this.newAnnotationRow());
      return;
    }
    const bl = a['by_label'] as Record<string, unknown> | undefined;
    const ba = a['by_algorithm_code'] as Record<string, unknown> | undefined;
    if (bl && typeof bl === 'object') {
      for (const [key, v] of Object.entries(bl)) {
        this._pushAnnotationFromStyle('by_label', key, v);
      }
    }
    if (ba && typeof ba === 'object') {
      for (const [key, v] of Object.entries(ba)) {
        this._pushAnnotationFromStyle('by_code', key, v);
      }
    }
    if (this.annotationMapRows.length === 0) {
      this.annotationMapRows.push(this.newAnnotationRow());
    }
  }

  private _pushAnnotationFromStyle(
    map: 'by_label' | 'by_code',
    key: string,
    v: unknown,
  ): void {
    if (!v || typeof v !== 'object') {
      return;
    }
    const o = v as { bgr?: number[]; label?: string | null };
    const bgr = o.bgr;
    const b = bgr && bgr.length > 0 ? Math.round(Number(bgr[0])) : 0;
    const g0 = bgr && bgr.length > 1 ? Math.round(Number(bgr[1])) : 0;
    const r0 = bgr && bgr.length > 2 ? Math.round(Number(bgr[2])) : 255;
    this.annotationMapRows.push(
      this.newAnnotationRow({
        map: map === 'by_code' ? 'by_code' : 'by_label',
        key,
        b, g: g0, r: r0,
        label: o.label != null && o.label !== '' ? String(o.label) : '',
      }),
    );
  }

  get cascadeRows(): FormArray<FormGroup> {
    return this.detectionGroup.get('cascadeRows') as FormArray<FormGroup>;
  }

  ngOnInit(): void {
    if (!this.data) {
      this.streamGroup.controls['camera_id'].setValidators([Validators.required]);
      this.streamGroup.controls['model_id'].setValidators([Validators.required]);
      if (this.defaultCameraIdForCreate) {
        this.streamGroup.patchValue({ camera_id: this.defaultCameraIdForCreate });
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
          this.cascadeRows.push(this.newCascadeRow(raw as Record<string, unknown>));
        }
      }
    }

    this._loadAnnotationRows();

    this.advancedGroup.controls['roi_enabled'].valueChanges
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => setTimeout(() => this.redrawRoiCanvas(), 0));
    this.advancedGroup.controls['roi_kind'].valueChanges
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => setTimeout(() => this.redrawRoiCanvas(), 0));
  }

  ngAfterViewInit(): void {
    setTimeout(() => this.redrawRoiCanvas(), 0);
    setTimeout(() => this.redrawRoiCanvas(), 200);
    if (this.focusRoiAfterOpen) {
      setTimeout(() => {
        if (this.pipelineStepper) {
          this.pipelineStepper.selectedIndex = 2;
        }
        const el = typeof document !== 'undefined' ? document.getElementById('pipeline-roi-section') : null;
        el?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        if (!this.advancedGroup.controls['roi_enabled'].value) {
          this.advancedGroup.patchValue({ roi_enabled: true });
          setTimeout(() => this.redrawRoiCanvas(), 0);
        }
      }, 350);
    }
  }

  @HostListener('window:resize')
  onWindowResize(): void {
    this.redrawRoiCanvas();
  }

  onRoiCanvasClick(ev: MouseEvent): void {
    if (!this.advancedGroup.controls['roi_enabled'].value || this.advancedGroup.controls['roi_kind'].value !== 'polygon') {
      return;
    }
    const pts = this.roiPolygonPoints();
    if (pts.length >= 32) {
      this.toastr.warning(
        this.translate.instant('PIPELINES.DIALOG.ROI_POLYGON_MAX'),
        this.translate.instant('PIPELINES.DIALOG.TOAST_TITLE_ERR'),
      );
      return;
    }
    const el = this.roiCanvasRef?.nativeElement;
    if (!el) return;
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return;
    const nx = Math.min(1, Math.max(0, (ev.clientX - r.left) / r.width));
    const ny = Math.min(1, Math.max(0, (ev.clientY - r.top) / r.height));
    this.roiPolygonPoints.update((p) => [...p, { x: nx, y: ny }]);
    this.redrawRoiCanvas();
  }

  undoRoiPolygonPoint(): void {
    this.roiPolygonPoints.update((p) => (p.length ? p.slice(0, -1) : p));
    this.redrawRoiCanvas();
  }

  clearRoiPolygon(): void {
    this.roiPolygonPoints.set([]);
    this.redrawRoiCanvas();
  }

  redrawRoiCanvas(): void {
    const wrap = this.roiCanvasWrapRef?.nativeElement;
    const canvas = this.roiCanvasRef?.nativeElement;
    if (!wrap || !canvas) return;
    const wCss = wrap.clientWidth;
    const hCss = wrap.clientHeight;
    if (wCss <= 1 || hCss <= 1) return;
    const dpr = Math.min(2, typeof window !== 'undefined' ? window.devicePixelRatio || 1 : 1);
    canvas.style.width = `${wCss}px`;
    canvas.style.height = `${hCss}px`;
    canvas.width = Math.round(wCss * dpr);
    canvas.height = Math.round(hCss * dpr);
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const w = wCss;
    const h = hCss;
    ctx.fillStyle = '#0a0e17';
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = 'rgba(148, 163, 184, 0.25)';
    ctx.lineWidth = 1;
    const step = Math.max(32, Math.round(w / 12));
    for (let x = 0; x <= w; x += step) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, h);
      ctx.stroke();
    }
    for (let y = 0; y <= h; y += step) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(w, y);
      ctx.stroke();
    }
    const pts = this.roiPolygonPoints();
    if (pts.length > 0) {
      ctx.beginPath();
      const px0 = pts[0].x * w;
      const py0 = pts[0].y * h;
      ctx.moveTo(px0, py0);
      for (let i = 1; i < pts.length; i++) {
        ctx.lineTo(pts[i].x * w, pts[i].y * h);
      }
      if (pts.length >= 3) {
        ctx.closePath();
        ctx.fillStyle = 'rgba(6, 182, 212, 0.12)';
        ctx.fill();
      }
      ctx.strokeStyle = 'rgba(6, 182, 212, 0.95)';
      ctx.lineWidth = 2;
      ctx.stroke();
    }
    ctx.fillStyle = '#e2e8f0';
    pts.forEach((p, i) => {
      const px = p.x * w;
      const py = p.y * h;
      ctx.beginPath();
      ctx.arc(px, py, 5, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = '#06b6d4';
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.fillStyle = '#0a0e17';
      ctx.font = '10px system-ui,sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(String(i + 1), px, py);
    });
  }

  newCascadeRow(m?: Record<string, unknown>): FormGroup {
    const et = m?.['event_threshold'];
    const fb = m?.['crop_fallback'] === 'skip_step' ? 'skip_step' : 'full_frame';
    return this.fb.group({
      algorithm_code: [String(m?.['algorithm_code'] ?? '').trim(), Validators.required],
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
      crop_from_previous: [m?.['crop_from_previous'] === true],
      crop_padding: [m?.['crop_padding'] != null ? Number(m['crop_padding']) : 0.08],
      crop_target_labels: [this._fmtCropLabels(m)],
      crop_source_algorithm_code: [String(m?.['crop_source_algorithm_code'] ?? '')],
      crop_fallback: [fb],
    });
  }

  private _fmtCropLabels(m?: Record<string, unknown>): string {
    const t = m?.['crop_target_labels'];
    if (Array.isArray(t)) {
      return t.map((x) => String(x).trim()).filter(Boolean).join(', ') || 'person';
    }
    return 'person';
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
      stream: {
        camera_id: string;
        model_id: string;
        confidence_threshold: number;
        target_fps: number;
      };
      advanced: Record<string, unknown>;
    };
    const raw = {
      ...nested.stream,
      ...nested.advanced,
    } as Record<string, unknown>;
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
        if (r['crop_from_previous'] === true) {
          obj['crop_from_previous'] = true;
          const pad = Number(r['crop_padding'] ?? 0.08);
          if (!Number.isNaN(pad)) obj['crop_padding'] = pad;
          const labs = String(r['crop_target_labels'] ?? 'person')
            .split(',')
            .map((s) => s.trim())
            .filter(Boolean);
          if (labs.length) obj['crop_target_labels'] = labs;
          const srcAlg = String(r['crop_source_algorithm_code'] ?? '').trim();
          if (srcAlg) obj['crop_source_algorithm_code'] = srcAlg;
          obj['crop_fallback'] = r['crop_fallback'] === 'skip_step' ? 'skip_step' : 'full_frame';
        }
        return obj;
      });

    if (modelsPayload.length) {
      base['models'] = modelsPayload;
    } else {
      delete base['models'];
    }

    delete base['roi_rect'];
    delete base['roi_polygon'];
    if (raw['roi_enabled']) {
      if (raw['roi_kind'] === 'polygon') {
        const poly = this.roiPolygonPoints();
        if (poly.length < 3) {
          this.saving.set(false);
          this.toastr.warning(
            this.translate.instant('PIPELINES.DIALOG.ROI_POLYGON_TOO_FEW'),
            this.translate.instant('PIPELINES.DIALOG.TOAST_TITLE_ERR'),
          );
          return;
        }
        base['roi_polygon'] = poly.map((p) => ({ x: p.x, y: p.y }));
      } else {
        const x = Number(raw['roi_x']);
        const y = Number(raw['roi_y']);
        const w = Number(raw['roi_w']);
        const h = Number(raw['roi_h']);
        if ([x, y, w, h].every((n) => !Number.isNaN(n)) && w > 0 && h > 0 && x + w <= 1.0001 && y + h <= 1.0001) {
          base['roi_rect'] = { x, y, w, h };
        }
      }
    }
    
    // Save Schedule
    if (raw['schedule_enabled'] !== null && raw['schedule_enabled'] !== undefined) {
      if (raw['schedule_enabled']) {
        base['schedule'] = {
          enabled: true,
          days: raw['schedule_days'] || [],
          time_start: raw['schedule_time_start'] || '00:00',
          time_end: raw['schedule_time_end'] || '23:59',
        };
      } else {
        delete base['schedule'];
      }
    }

    delete base['event_label_mode'];
    delete base['event_labels'];
    const elMode = String(raw['event_label_mode'] ?? 'any').toLowerCase();
    if (elMode === 'include' || elMode === 'exclude') {
      const labels = this._parseEventLabelsText(String(raw['event_labels_text'] ?? ''));
      if (!labels.length) {
        this.saving.set(false);
        this.toastr.warning(
          this.translate.instant('PIPELINES.DIALOG.ERR_EVENT_LABELS_REQUIRED'),
          this.translate.instant('PIPELINES.DIALOG.TOAST_TITLE_ERR'),
        );
        return;
      }
      base['event_label_mode'] = elMode;
      base['event_labels'] = labels;
    }

    delete base['event_media'];
    base['event_media'] = {
      record_snapshot: !!raw['record_snapshot'],
      record_clip: !!raw['record_clip'],
    };

    delete base['notify'];
    if (!raw['notify_enabled']) {
      base['notify'] = { enabled: false };
    } else {
      const nbuild: Record<string, unknown> = { enabled: true };
      const ets = this._parseEventTypesText(
        String(raw['notify_for_event_types_text'] ?? ''),
      );
      if (ets.length) {
        nbuild['for_event_types'] = ets;
      }
      const chAll = ['line', 'webhook', 'email', 'telegram', 'discord'] as const;
      const chSel = chAll.filter((c) => raw['notify_ch_' + c] === true);
      if (chSel.length < chAll.length) {
        nbuild['channel_subset'] = chSel;
      }
      base['notify'] = nbuild;
    }

    delete base['annotation_style'];
    const byAl: Record<string, { bgr: number[]; label?: string }> = {};
    const byAc: Record<string, { bgr: number[]; label?: string }> = {};
    for (const c of this.annotationMapRows.controls) {
      const gr = c.getRawValue() as {
        map: string;
        key: string;
        b: string | number;
        g: string | number;
        r: string | number;
        displayLabel: string;
      };
      const keyTrim = (gr['key'] ?? '').toString().trim();
      if (!keyTrim) {
        continue;
      }
      const b = Math.max(0, Math.min(255, Math.round(Number(gr['b']) || 0)));
      const g0 = Math.max(0, Math.min(255, Math.round(Number(gr['g']) || 0)));
      const r0 = Math.max(0, Math.min(255, Math.round(Number(gr['r']) || 0)));
      const o: { bgr: number[]; label?: string } = { bgr: [b, g0, r0] };
      const dlab = (gr['displayLabel'] ?? '').toString().trim();
      if (dlab) {
        o['label'] = dlab;
      }
      if (gr['map'] === 'by_code') {
        byAc[keyTrim] = o;
      } else {
        byAl[keyTrim] = o;
      }
    }
    if (Object.keys(byAl).length > 0 || Object.keys(byAc).length > 0) {
      const ast: Record<string, unknown> = {};
      if (Object.keys(byAl).length) {
        ast['by_label'] = byAl;
      }
      if (Object.keys(byAc).length) {
        ast['by_algorithm_code'] = byAc;
      }
      base['annotation_style'] = ast;
    }

    const aiConfig: Record<string, unknown> = {
      ...base,
      confidence_threshold: raw['confidence_threshold'],
      target_fps: raw['target_fps'],
      face_alert_mode: raw['face_alert_mode'],
      event_threshold: raw['event_threshold'],
      face_threshold: raw['face_threshold'],
      event_cooldown_seconds: raw['event_cooldown_seconds'],
    };

    const obs = this.data
      ? this.pipelineService.update(this.data.id, { ai_config: aiConfig })
      : this.pipelineService.create({
          camera_id: String(raw['camera_id']),
          model_id: String(raw['model_id']),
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
