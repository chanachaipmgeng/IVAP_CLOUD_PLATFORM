import { ChangeDetectionStrategy, Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';
import { TranslateModule } from '@ngx-translate/core';
import { MatIconModule } from '@angular/material/icon';

export interface KpiItem {
  /** Translate key OR pre-translated label */
  labelKey?: string;
  label?: string;
  value: string | number;
  icon?: string;
  /** Accent color hint maps to a CSS variable */
  tone?: 'cyan' | 'green' | 'purple' | 'orange' | 'red' | 'blue' | 'magenta';
  hint?: string;
  hintKey?: string;
  delta?: number;
  /** Optional sub-text under the value */
  suffix?: string;
  /** Loading state — show skeleton in place of value */
  loading?: boolean;
}

const TONE_VAR: Record<NonNullable<KpiItem['tone']>, string> = {
  cyan: 'var(--accent-cyan)',
  green: 'var(--accent-green)',
  purple: 'var(--accent-purple)',
  orange: 'var(--accent-orange)',
  red: 'var(--accent-red)',
  blue: 'var(--accent-blue)',
  magenta: 'var(--accent-magenta)',
};

@Component({
  selector: 'app-kpi-strip',
  standalone: true,
  imports: [CommonModule, TranslateModule, MatIconModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div
      class="grid gap-3"
      [class.grid-cols-1]="items.length === 1"
      [class.sm:grid-cols-2]="items.length >= 2"
      [class.md:grid-cols-3]="items.length >= 3"
      [class.lg:grid-cols-4]="items.length >= 4"
      [class.xl:grid-cols-5]="items.length >= 5"
    >
      @for (item of items; track item.labelKey || item.label) {
        <div
          [class]="
            'rounded-2xl p-4 glass-panel cyber-border-hover kpi-accent-card kpi-accent-card--' +
            (item.tone || 'cyan') +
            ' transition-all'
          "
          [attr.aria-label]="item.labelKey ? (item.labelKey | translate) : item.label"
        >
          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0">
              <p
                class="text-[11px] uppercase tracking-wider font-semibold text-muted truncate"
              >
                {{ item.labelKey ? (item.labelKey | translate) : item.label }}
              </p>
              @if (item.loading) {
                <div
                  class="mt-2 h-7 w-20 rounded animate-pulse"
                  style="background: var(--bg-input);"
                ></div>
              } @else {
                <p class="text-2xl font-bold mt-1 leading-tight" [style.color]="toneColor(item)">
                  {{ item.value }}
                  @if (item.suffix) {
                    <span class="text-sm text-muted font-normal">{{ item.suffix }}</span>
                  }
                </p>
              }
              @if (item.hintKey || item.hint) {
                <p class="text-[11px] mt-1 text-muted leading-snug">
                  {{ item.hintKey ? (item.hintKey | translate) : item.hint }}
                </p>
              }
            </div>
            @if (item.icon) {
              <span
                class="icon-tile icon-tile--md w-10 h-10 rounded-xl"
                [style.background]="iconBg(item)"
                [style.color]="toneColor(item)"
              >
                <mat-icon>{{ item.icon }}</mat-icon>
              </span>
            }
          </div>
          @if (item.delta !== undefined && item.delta !== null) {
            <div class="mt-3 inline-flex items-center gap-1 text-[11px] font-semibold">
              <mat-icon
                class="!text-sm !w-4 !h-4"
                [style.color]="item.delta >= 0 ? 'var(--accent-green)' : 'var(--accent-red)'"
              >{{ item.delta >= 0 ? 'trending_up' : 'trending_down' }}</mat-icon>
              <span [style.color]="item.delta >= 0 ? 'var(--accent-green)' : 'var(--accent-red)'">
                {{ item.delta >= 0 ? '+' : '' }}{{ item.delta }}%
              </span>
            </div>
          }
        </div>
      }
    </div>
  `,
})
export class KpiStripComponent {
  @Input() items: KpiItem[] = [];

  toneColor(item: KpiItem): string {
    return TONE_VAR[item.tone || 'cyan'];
  }

  iconBg(item: KpiItem): string {
    const map: Record<NonNullable<KpiItem['tone']>, string> = {
      cyan: 'rgba(6, 182, 212, 0.12)',
      green: 'rgba(16, 185, 129, 0.12)',
      purple: 'rgba(139, 92, 246, 0.12)',
      orange: 'rgba(245, 158, 11, 0.12)',
      red: 'rgba(239, 68, 68, 0.12)',
      blue: 'rgba(59, 130, 246, 0.12)',
      magenta: 'rgba(217, 70, 239, 0.12)',
    };
    return map[item.tone || 'cyan'];
  }
}
