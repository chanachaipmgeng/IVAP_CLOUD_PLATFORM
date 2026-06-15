import { Component, input } from '@angular/core';
import { ReactiveFormsModule, FormControl } from '@angular/forms';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { IvapFormFieldDirective } from '../ivap-form-field/ivap-form-field.directive';
import { MatFormFieldModule } from '@angular/material/form-field';
import { IVAP_FIELD_WIDTH_FULL } from '../ivap-form-field/ivap-form-field.constants';

export interface SelectOption {
  value: string;
  label: string;
}

@Component({
  selector: 'app-form-field',
  standalone: true,
  imports: [ReactiveFormsModule, MatFormFieldModule, IvapFormFieldDirective, MatInputModule, MatSelectModule],
  template: `
    <mat-form-field ivapField="form" [ivapFieldWidth]="widthFull">
      <mat-label>{{ label() }}</mat-label>

      @switch (type()) {
        @case ('select') {
          <mat-select [formControl]="control()">
            @for (opt of options(); track opt.value) {
              <mat-option [value]="opt.value">{{ opt.label }}</mat-option>
            }
          </mat-select>
        }
        @case ('textarea') {
          <textarea matInput [formControl]="control()" [placeholder]="placeholder()" [rows]="rows()"></textarea>
        }
        @default {
          <input matInput [type]="type()" [formControl]="control()" [placeholder]="placeholder()" />
        }
      }

      @if (hint()) {
        <mat-hint>{{ hint() }}</mat-hint>
      }
      @if (control().invalid && control().touched) {
        <mat-error>{{ errorMessage() }}</mat-error>
      }
    </mat-form-field>
  `,
})
export class FormFieldComponent {
  protected readonly widthFull = IVAP_FIELD_WIDTH_FULL;

  readonly label = input('');
  readonly type = input<'text' | 'number' | 'email' | 'password' | 'select' | 'textarea'>('text');
  readonly control = input.required<FormControl>();
  readonly placeholder = input('');
  readonly hint = input('');
  readonly errorMessage = input('This field is required');
  readonly options = input<SelectOption[]>([]);
  readonly rows = input(3);
}
