import { Component, computed, input } from '@angular/core';
import { TranslateModule } from '@ngx-translate/core';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'app-password-strength-meter',
  standalone: true,
  imports: [TranslateModule, CommonModule],
  template: `
    <div class="mt-2 w-full flex flex-col gap-1">
      <div class="flex justify-between items-center text-xs">
        <span style="color: var(--text-secondary);">{{ 'AUTH.PASSWORD_STRENGTH' | translate }}</span>
        <span [style.color]="strengthColor()">{{ strengthLabel() | translate }}</span>
      </div>
      <div class="flex gap-1 h-1 w-full rounded-full overflow-hidden" style="background: var(--bg-secondary);">
        <div class="h-full transition-all duration-300" [ngClass]="strengthScore() >= 1 ? strengthBgClass() : 'bg-transparent'" style="width: 25%;"></div>
        <div class="h-full transition-all duration-300" [ngClass]="strengthScore() >= 2 ? strengthBgClass() : 'bg-transparent'" style="width: 25%;"></div>
        <div class="h-full transition-all duration-300" [ngClass]="strengthScore() >= 3 ? strengthBgClass() : 'bg-transparent'" style="width: 25%;"></div>
        <div class="h-full transition-all duration-300" [ngClass]="strengthScore() >= 4 ? strengthBgClass() : 'bg-transparent'" style="width: 25%;"></div>
      </div>
    </div>
  `
})
export class PasswordStrengthMeterComponent {
  readonly password = input('');

  /** Derived from password — replaces ngOnChanges + mutable state. */
  readonly strengthScore = computed(() => {
    const pwd = this.password();
    if (!pwd) return 0;
    let score = 0;
    if (pwd.length >= 8) score += 1;
    if (/[a-z]/.test(pwd) && /[A-Z]/.test(pwd)) score += 1;
    if (/\d/.test(pwd)) score += 1;
    if (/[^a-zA-Z0-9]/.test(pwd)) score += 1;
    return score;
  });

  readonly strengthLabel = computed(() => {
    switch (this.strengthScore()) {
      case 0: return 'AUTH.STRENGTH_NONE';
      case 1: return 'AUTH.STRENGTH_WEAK';
      case 2: return 'AUTH.STRENGTH_FAIR';
      case 3: return 'AUTH.STRENGTH_GOOD';
      case 4: return 'AUTH.STRENGTH_STRONG';
      default: return 'AUTH.STRENGTH_NONE';
    }
  });

  readonly strengthColor = computed(() => {
    switch (this.strengthScore()) {
      case 0: return 'var(--text-muted)';
      case 1: return 'var(--status-error, #f44336)';
      case 2: return 'var(--status-warning, #ff9800)';
      case 3: return 'var(--accent-blue, #2196f3)';
      case 4: return 'var(--status-success, #4caf50)';
      default: return 'var(--text-muted)';
    }
  });

  readonly strengthBgClass = computed(() => {
    switch (this.strengthScore()) {
      case 0:
      case 1: return 'bg-red-500';
      case 2: return 'bg-orange-400';
      case 3: return 'bg-blue-500';
      case 4: return 'bg-green-500';
      default: return 'bg-gray-400';
    }
  });
}
