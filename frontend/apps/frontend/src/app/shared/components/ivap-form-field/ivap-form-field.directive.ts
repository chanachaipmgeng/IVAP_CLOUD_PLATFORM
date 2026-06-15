import { computed, Directive, inject, input, OnInit } from '@angular/core';
import { MatFormField } from '@angular/material/form-field';

export type IvapFormFieldVariant = 'toolbar' | 'form' | 'dialog';

/**
 * Cyber-themed `mat-form-field` styling — apply on the field itself (not a wrapper).
 *
 * ```html
 * <mat-form-field ivapField="toolbar" [ivapFieldWidth]="fieldWidthSm">
 *   <mat-label>…</mat-label>
 *   <mat-select>…</mat-select>
 * </mat-form-field>
 * ```
 */
@Directive({
  selector: 'mat-form-field[ivapField]',
  standalone: true,
  host: {
    '[class]': 'hostClasses()',
    '[class.!inline-block]': 'hostInline()',
    '[class.!w-auto]': 'hostInline()',
  },
})
export class IvapFormFieldDirective implements OnInit {
  ivapField = input<IvapFormFieldVariant>('form');
  ivapFieldWidth = input('');
  ivapFieldInline = input(false);

  private readonly matFormField = inject(MatFormField);

  hostClasses = computed(() => {
    const variant = this.ivapField();
    const classes = ['ivap-form-field', `ivap-form-field--${variant}`];
    if (variant === 'toolbar') {
      classes.push('dense-field', '!mb-0');
    }
    const extra = this.ivapFieldWidth().trim();
    if (extra) {
      classes.push(...extra.split(/\s+/).filter(Boolean));
    }
    return classes.join(' ');
  });

  hostInline = this.ivapFieldInline;

  ngOnInit(): void {
    this.matFormField.appearance = 'outline';
    this.matFormField.subscriptSizing = 'dynamic';
  }
}
