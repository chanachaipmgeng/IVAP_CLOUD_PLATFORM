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
import { newCascadeRow } from '@app/features/pipelines/pipeline-dialog-form.util';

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
