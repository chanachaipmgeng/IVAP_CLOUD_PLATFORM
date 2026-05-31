import { Component, Input } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';

@Component({
  selector: 'app-statistics-card',
  standalone: true,
  imports: [MatIconModule],
  template: `
    <div class="cyber-border rounded-xl p-5 bg-stat-card flex items-center gap-4">
      <div class="w-12 h-12 rounded-lg flex items-center justify-center"
           [style.background]="iconBg">
        <mat-icon [style.color]="iconColor" class="!text-2xl !w-6 !h-6">{{ icon }}</mat-icon>
      </div>
      <div class="flex-1 min-w-0">
        <p class="text-xs text-muted uppercase tracking-wider truncate">{{ label }}</p>
        <p class="text-2xl font-bold font-mono" [style.color]="valueColor || 'var(--text-primary)'">{{ value }}</p>
        @if (subtitle) {
          <p class="text-xs text-secondary truncate">{{ subtitle }}</p>
        }
      </div>
      @if (trend) {
        <div class="text-xs font-medium px-2 py-0.5 rounded-full"
             [class]="trend > 0 ? 'bg-green-500/20 text-green-400' : 'bg-red-500/20 text-red-400'">
          {{ trend > 0 ? '+' : '' }}{{ trend }}%
        </div>
      }
    </div>
  `,
})
export class StatisticsCardComponent {
  @Input() icon = 'bar_chart';
  @Input() label = '';
  @Input() value: string | number = '0';
  @Input() subtitle = '';
  @Input() trend?: number;
  @Input() iconBg = 'rgba(6, 182, 212, 0.12)';
  @Input() iconColor = 'var(--accent-cyan)';
  @Input() valueColor = 'var(--text-primary)';
}
