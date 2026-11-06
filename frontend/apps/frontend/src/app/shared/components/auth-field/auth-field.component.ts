import { Component, DestroyRef, input, OnInit, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  AbstractControl,
  ControlContainer,
  FormGroupDirective,
  ReactiveFormsModule,
} from '@angular/forms';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { TranslateModule } from '@ngx-translate/core';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';

@Component({
  selector: 'app-auth-field',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    MatFormFieldModule,
    MatInputModule,
    MatIconModule,
    MatButtonModule,
    TranslateModule,
    IvapFormFieldDirective,
  ],
  viewProviders: [{ provide: ControlContainer, useExisting: FormGroupDirective }],
  template: `
    <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full auth-field">
      <mat-label>{{ label() }}</mat-label>
      @if (prefixIcon()) {
        <mat-icon matPrefix [style.color]="prefixColor()" aria-hidden="true">{{ prefixIcon() }}</mat-icon>
      }

      @switch (type()) {
        @case ('textarea') {
          <textarea
            matInput
            [formControlName]="name()"
            [rows]="rows()"
            [placeholder]="placeholder()"
            [attr.id]="inputId()"
          ></textarea>
        }
        @case ('password') {
          <input
            matInput
            [formControlName]="name()"
            [type]="hidePassword() ? 'password' : 'text'"
            [placeholder]="placeholder()"
            [attr.autocomplete]="autocomplete()"
            [attr.id]="inputId()"
            (keyup)="onPasswordKey($event)"
            (blur)="capsLockOn.set(false)"
          />
        }
        @default {
          <input
            matInput
            [formControlName]="name()"
            [type]="type()"
            [placeholder]="placeholder()"
            [attr.autocomplete]="autocomplete()"
            [attr.id]="inputId()"
          />
        }
      }

      @if (type() === 'password') {
        <button
          mat-icon-button
          matSuffix
          type="button"
          (click)="hidePassword.set(!hidePassword())"
          tabindex="-1"
          [attr.aria-label]="(hidePassword() ? 'AUTH.PASSWORD_SHOW' : 'AUTH.PASSWORD_HIDE') | translate"
        >
          <mat-icon style="color: var(--text-muted); font-size: 18px;" aria-hidden="true">
            {{ hidePassword() ? 'visibility_off' : 'visibility' }}
          </mat-icon>
        </button>
      }

      @if (capsLockOn()) {
        <mat-hint>
          <span class="inline-flex items-center gap-1" style="color: var(--accent-orange, #f59e0b);">
            <mat-icon style="font-size: 13px; width: 13px; height: 13px;" aria-hidden="true">keyboard_capslock</mat-icon>
            {{ 'AUTH.CAPS_LOCK' | translate }}
          </span>
        </mat-hint>
      } @else if (hint()) {
        <mat-hint>{{ hint() }}</mat-hint>
      }
      @for (msg of errorMessages(); track msg) {
        <mat-error>{{ msg }}</mat-error>
      }
    </mat-form-field>
  `,
})
export class AuthFieldComponent implements OnInit {
  private controlContainer = inject(ControlContainer, { optional: true });
  private destroyRef = inject(DestroyRef);

  readonly name = input.required<string>();
  readonly label = input.required<string>();
  readonly placeholder = input('');
  readonly hint = input('');
  readonly prefixIcon = input('');
  readonly prefixColor = input('var(--accent-cyan)');
  readonly type = input<'text' | 'email' | 'password' | 'tel' | 'textarea'>('text');
  readonly rows = input(3);
  readonly autocomplete = input('');
  readonly inputId = input('');
  /** Map validator error key → i18n message (shown when control touched + invalid). */
  readonly errors = input<Record<string, string>>({});

  hidePassword = signal(true);
  capsLockOn = signal(false);
  errorMessages = signal<string[]>([]);

  onPasswordKey(event: KeyboardEvent): void {
    this.capsLockOn.set(event.getModifierState?.('CapsLock') ?? false);
  }

  ngOnInit(): void {
    const ctrl = this.controlContainer?.control?.get(this.name());
    if (!ctrl) return;
    const refresh = () => this.errorMessages.set(this.collectErrors(ctrl));
    refresh();
    ctrl.statusChanges.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(refresh);
    ctrl.valueChanges.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(refresh);
  }

  private collectErrors(ctrl: AbstractControl): string[] {
    if (!ctrl.touched || !ctrl.errors) return [];
    return Object.keys(ctrl.errors)
      .filter((key) => this.errors()[key])
      .map((key) => this.errors()[key]);
  }
}
