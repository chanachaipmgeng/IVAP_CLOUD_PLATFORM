import { Component, Input, OnChanges, SimpleChanges } from '@angular/core';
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
        <span [style.color]="strengthColor">{{ strengthLabel | translate }}</span>
      </div>
      <div class="flex gap-1 h-1 w-full rounded-full overflow-hidden" style="background: var(--bg-secondary);">
        <div class="h-full transition-all duration-300" [ngClass]="strengthScore >= 1 ? strengthBgClass : 'bg-transparent'" style="width: 25%;"></div>
        <div class="h-full transition-all duration-300" [ngClass]="strengthScore >= 2 ? strengthBgClass : 'bg-transparent'" style="width: 25%;"></div>
        <div class="h-full transition-all duration-300" [ngClass]="strengthScore >= 3 ? strengthBgClass : 'bg-transparent'" style="width: 25%;"></div>
        <div class="h-full transition-all duration-300" [ngClass]="strengthScore >= 4 ? strengthBgClass : 'bg-transparent'" style="width: 25%;"></div>
      </div>
    </div>
  `
})
export class PasswordStrengthMeterComponent implements OnChanges {
  @Input() password = '';

  strengthScore = 0; // 0 to 4
  strengthLabel = 'AUTH.STRENGTH_NONE';
  strengthColor = 'var(--text-muted)';
  strengthBgClass = 'bg-gray-400';

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['password']) {
      this.calculateStrength(this.password || '');
    }
  }

  private calculateStrength(password: string): void {
    if (!password) {
      this.strengthScore = 0;
      this.strengthLabel = 'AUTH.STRENGTH_NONE';
      this.strengthColor = 'var(--text-muted)';
      this.strengthBgClass = 'bg-gray-400';
      return;
    }

    let score = 0;
    
    // Length
    if (password.length >= 8) score += 1;
    
    // Contains lowercase & uppercase
    if (/[a-z]/.test(password) && /[A-Z]/.test(password)) score += 1;
    
    // Contains numbers
    if (/\d/.test(password)) score += 1;
    
    // Contains special characters
    if (/[^a-zA-Z0-9]/.test(password)) score += 1;

    this.strengthScore = score;

    switch (score) {
      case 0:
      case 1:
        this.strengthLabel = 'AUTH.STRENGTH_WEAK';
        this.strengthColor = 'var(--status-error, #f44336)';
        this.strengthBgClass = 'bg-red-500';
        break;
      case 2:
        this.strengthLabel = 'AUTH.STRENGTH_FAIR';
        this.strengthColor = 'var(--status-warning, #ff9800)';
        this.strengthBgClass = 'bg-orange-400';
        break;
      case 3:
        this.strengthLabel = 'AUTH.STRENGTH_GOOD';
        this.strengthColor = 'var(--accent-blue, #2196f3)';
        this.strengthBgClass = 'bg-blue-500';
        break;
      case 4:
        this.strengthLabel = 'AUTH.STRENGTH_STRONG';
        this.strengthColor = 'var(--status-success, #4caf50)';
        this.strengthBgClass = 'bg-green-500';
        break;
    }
  }
}
