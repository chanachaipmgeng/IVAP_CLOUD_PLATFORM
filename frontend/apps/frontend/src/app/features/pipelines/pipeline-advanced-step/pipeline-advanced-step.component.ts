import { Component, inject, input, model } from '@angular/core';
import { AbstractControl, FormArray, FormBuilder, FormGroup, ReactiveFormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatStepperModule } from '@angular/material/stepper';
import { MatTimepickerModule } from '@angular/material/timepicker';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslateModule } from '@ngx-translate/core';
import { ALERT_SOUND_CATALOG } from '@app/core/config/alert-sound-catalog';
import { CameraResponse } from '@app/core/models';
import { AlertSoundService } from '@app/core/services/alert-sound.service';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { newAnnotationRow as createAnnotationRow } from '@app/features/pipelines/pipeline-dialog-form.util';
import { PipelineRoiEditorComponent } from '@app/features/pipelines/pipeline-roi-editor/pipeline-roi-editor.component';

@Component({
  selector: 'app-pipeline-advanced-step',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatExpansionModule,
    MatSlideToggleModule,
    MatCheckboxModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatIconModule,
    MatTooltipModule,
    MatStepperModule,
    MatTimepickerModule,
    TranslateModule,
    IvapFormFieldDirective,
    PipelineRoiEditorComponent,
  ],
  templateUrl: './pipeline-advanced-step.component.html',
  styleUrl: './pipeline-advanced-step.component.scss',
})
export class PipelineAdvancedStepComponent {
  private readonly fb = inject(FormBuilder);
  readonly alertSound = inject(AlertSoundService);
  readonly soundCatalog = ALERT_SOUND_CATALOG;

  readonly advancedGroup = input.required<FormGroup>();
  readonly focusRoiAfterOpen = input(false);
  readonly polygonPoints = model<{ x: number; y: number }[]>([]);
  readonly cameraId = input<string | null>(null);
  readonly cameras = input.required<CameraResponse[]>();

  get annotationMapRows(): FormArray<FormGroup> {
    return this.advancedGroup().get('annotationMapRows') as FormArray<FormGroup>;
  }

  clipDurationHintSec(): number {
    const raw = this.advancedGroup().getRawValue() as Record<string, unknown>;
    const pre = Math.max(0, Number(raw['clip_pre_seconds']) || 0);
    const post = Math.max(0, Number(raw['clip_post_seconds']) || 0);
    return pre + post;
  }

  clipTimelineFlex(): { pre: number; post: number } {
    const raw = this.advancedGroup().getRawValue() as Record<string, unknown>;
    const pre = Math.max(0, Number(raw['clip_pre_seconds']) || 0);
    const post = Math.max(0, Number(raw['clip_post_seconds']) || 0);
    const sum = pre + post || 1;
    return { pre: pre / sum, post: post / sum };
  }

  previewPipelineSound(): void {
    const v = String(this.advancedGroup().get('alert_sound')?.value ?? '').trim();
    this.alertSound.preview(v || this.alertSound.defaultSound());
  }

  newAnnotationRow(m?: {
    map: 'by_label' | 'by_code';
    key: string;
    b: number;
    g: number;
    r: number;
    label: string;
  }): FormGroup {
    return createAnnotationRow(this.fb, m);
  }

  addAnnotationRow(): void {
    this.annotationMapRows.push(this.newAnnotationRow());
  }

  annotationRowColorHex(row: AbstractControl): string {
    const r = Math.max(0, Math.min(255, Number(row.get('r')?.value ?? 0)));
    const g = Math.max(0, Math.min(255, Number(row.get('g')?.value ?? 0)));
    const b = Math.max(0, Math.min(255, Number(row.get('b')?.value ?? 0)));
    return `#${[r, g, b].map((n) => Math.round(n).toString(16).padStart(2, '0')).join('')}`;
  }

  annotationRowSwatch(row: AbstractControl): string {
    return this.annotationRowColorHex(row);
  }

  onAnnotationColorChange(row: AbstractControl, hex: string): void {
    const m = /^#?([0-9a-fA-F]{6})$/.exec((hex || '').trim());
    if (!m) return;
    const int = parseInt(m[1], 16);
    const r = (int >> 16) & 0xff;
    const g = (int >> 8) & 0xff;
    const b = int & 0xff;
    row.get('r')?.setValue(r);
    row.get('g')?.setValue(g);
    row.get('b')?.setValue(b);
    row.markAsDirty();
  }

  removeAnnotationRow(i: number): void {
    this.annotationMapRows.removeAt(i);
    if (this.annotationMapRows.length === 0) {
      this.annotationMapRows.push(this.newAnnotationRow());
    }
  }
}
