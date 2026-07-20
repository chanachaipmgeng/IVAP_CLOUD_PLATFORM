import { Component, computed, input } from '@angular/core';
import { CommonModule } from '@angular/common';

export type BadgeStatus = 'live' | 'offline' | 'error' | 'warning' | 'info' | 'success';

@Component({
  selector: 'app-badge',
  standalone: true,
  imports: [CommonModule],
  template: `
    <span
      class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-medium transition-colors"
      [ngClass]="wrapperClass()"
    >
      @if (showDot()) {
      <span
        class="w-1.5 h-1.5 rounded-full"
        [ngClass]="dotClass()"
        [style.background]="dotColor()"
      ></span>
      }
      <ng-content></ng-content>
      {{ text() }}
    </span>
  `,
})
export class AppBadgeComponent {
  readonly status = input<BadgeStatus>('info');
  readonly text = input('');
  readonly showDot = input(true);
  readonly pulse = input<boolean | null>(null);

  readonly wrapperClass = computed(() => {
    switch (this.status()) {
      case 'live':
      case 'success':
        return 'status-live';
      case 'offline':
      case 'error':
        return 'status-offline';
      case 'warning':
        return 'status-warning';
      case 'info':
      default:
        return 'status-info';
    }
  });

  readonly dotClass = computed(() => {
    const shouldPulse = this.pulse() !== null ? this.pulse() : (this.status() === 'live' || this.status() === 'success');
    return shouldPulse ? 'animate-pulse-glow' : '';
  });

  readonly dotColor = computed(() => {
    switch (this.status()) {
      case 'live':
      case 'success':
        return 'var(--accent-green)';
      case 'offline':
      case 'error':
        return 'var(--accent-red)';
      case 'warning':
        return 'var(--accent-orange, #f59e0b)';
      case 'info':
      default:
        return 'var(--accent-cyan)';
    }
  });
}
