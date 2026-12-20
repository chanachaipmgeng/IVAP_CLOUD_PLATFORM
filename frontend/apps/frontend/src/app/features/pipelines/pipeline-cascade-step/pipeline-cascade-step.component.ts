import { CdkDragDrop, DragDropModule, moveItemInArray } from '@angular/cdk/drag-drop';
import { ChangeDetectionStrategy, Component, inject, input, output } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormArray, FormBuilder, FormGroup, ReactiveFormsModule } from '@angular/forms';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatStepperModule } from '@angular/material/stepper';
import { TranslateModule } from '@ngx-translate/core';
import { AlgorithmDefinition, AIModelResponse } from '@app/core/models';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { JsonSchemaFormComponent } from '@app/shared/components/json-schema-form/json-schema-form.component';
import { newCascadeRow } from '@app/features/pipelines/pipeline-dialog-form.util';

const TRACKING_RULES = new Set([
  'people_counting',
  'loitering',
  'dwell_time',
  'prolonged_stillness',
  'escalator_reverse',
  'left_object',
  'ship_crossing_line',
]);

@Component({
  selector: 'app-pipeline-cascade-step',
  standalone: true,
  host: { class: 'block' },
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    CommonModule,
    ReactiveFormsModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatIconModule,
    MatTooltipModule,
    MatSlideToggleModule,
    DragDropModule,
    IvapFormFieldDirective,
    TranslateModule,
    MatStepperModule,
    JsonSchemaFormComponent,
  ],
  templateUrl: './pipeline-cascade-step.component.html',
})
export class PipelineCascadeStepComponent {
  detectionGroup = input.required<FormGroup>();
  algorithms = input<AlgorithmDefinition[]>([]);
  models = input<AIModelResponse[]>([]);
  cascadeChanged = output<void>();

  private fb = inject(FormBuilder);

  get cascadeRows(): FormArray<FormGroup> {
    return this.detectionGroup().get('cascadeRows') as FormArray<FormGroup>;
  }

  addCascadeRow(): void {
    this.cascadeRows.push(newCascadeRow(this.fb));
  }

  removeCascadeRow(index: number): void {
    this.cascadeRows.removeAt(index);
  }

  selectableAlgorithms(row: FormGroup): AlgorithmDefinition[] {
    const current = String(row.get('algorithm_code')?.value ?? '');
    return this.algorithms().filter((algo) => {
      if (algo.code === current) return true;
      return algo.runtime_ready !== false;
    });
  }

  algorithmFor(row: FormGroup): AlgorithmDefinition | undefined {
    const code = String(row.get('algorithm_code')?.value ?? '');
    return this.algorithms().find((algo) => algo.code === code);
  }

  orphanModelPath(row: FormGroup): string | null {
    const path = String(row.get('model_path')?.value ?? '').trim();
    if (!path) return null;
    if (this.models().some((model) => model.file_path === path)) return null;
    return path;
  }

  pluginSchema(row: FormGroup): Record<string, unknown> | null {
    const algo = this.algorithmFor(row);
    if (!algo || algo.model_type !== 'custom_logic') return null;
    return (algo.config_schema as Record<string, unknown> | null) ?? null;
  }

  pluginValue(row: FormGroup): Record<string, unknown> {
    const value = row.get('plugin_config')?.value;
    return value && typeof value === 'object' ? (value as Record<string, unknown>) : {};
  }

  onPluginConfig(row: FormGroup, value: Record<string, unknown>): void {
    row.get('plugin_config')?.setValue(value);
    row.markAsDirty();
    this.cascadeChanged.emit();
  }

  onAlgorithmPicked(row: FormGroup): void {
    const algo = this.algorithmFor(row);
    if (algo) {
      row.get('model_type')?.setValue(algo.model_type);
      const defaults = algo.default_config && typeof algo.default_config === 'object'
        ? { ...algo.default_config }
        : {};
      row.get('plugin_config')?.setValue(algo.model_type === 'custom_logic' ? defaults : {});
      if (algo.model_type === 'custom_logic' && TRACKING_RULES.has(algo.code)) {
        this.enableTrackerOnEarlierDetectionRows(row);
      }
    }
    this.cascadeChanged.emit();
  }

  private enableTrackerOnEarlierDetectionRows(ruleRow: FormGroup): void {
    const rows = this.cascadeRows.controls;
    const ruleIndex = rows.indexOf(ruleRow);
    for (let i = 0; i < ruleIndex; i += 1) {
      const prev = rows[i];
      const modelType = String(prev.get('model_type')?.value ?? '');
      const tracker = String(prev.get('tracker')?.value ?? '').trim();
      if (modelType !== 'custom_logic' && !tracker) {
        prev.get('tracker')?.setValue('bytetrack');
      }
    }
  }

  onCascadeDrop(event: CdkDragDrop<FormGroup[]>): void {
    if (event.previousIndex === event.currentIndex) return;
    const arr = this.cascadeRows;
    const controls = arr.controls.slice();
    moveItemInArray(controls, event.previousIndex, event.currentIndex);
    while (arr.length) arr.removeAt(0);
    for (const c of controls) arr.push(c);
    arr.markAsDirty();
    this.cascadeChanged.emit();
  }
}
