import { NgTemplateOutlet } from '@angular/common';
import { Component, computed, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatIconModule } from '@angular/material/icon';

export type KpiTone = 'cyan' | 'green' | 'orange' | 'purple' | 'blue' | 'magenta' | 'red';

const TONE_ICON_BG: Record<KpiTone, string> = {
  cyan: 'rgba(6, 182, 212, 0.15)',
  green: 'rgba(16, 185, 129, 0.15)',
  orange: 'rgba(245, 158, 11, 0.15)',
  purple: 'rgba(139, 92, 246, 0.18)',
  blue: 'rgba(59, 130, 246, 0.15)',
  magenta: 'rgba(217, 70, 239, 0.15)',
  red: 'rgba(239, 68, 68, 0.15)',
};

const TONE_ICON_COLOR: Record<KpiTone, string> = {
  cyan: 'var(--accent-cyan)',
  green: 'var(--accent-green)',
  orange: 'var(--accent-orange)',
  purple: 'var(--accent-purple)',
  blue: 'var(--accent-blue)',
  magenta: 'var(--accent-magenta)',
  red: 'var(--accent-red)',
};

const TONE_PROGRESS: Record<KpiTone, string> = { ...TONE_ICON_COLOR };

const FOCUS_RING: Record<KpiTone, string> = {
  cyan: 'focus-visible:ring-cyan-500/50',
  green: 'focus-visible:ring-emerald-500/50',
  orange: 'focus-visible:ring-amber-500/50',
  purple: 'focus-visible:ring-violet-500/50',
  blue: 'focus-visible:ring-blue-500/50',
  magenta: 'focus-visible:ring-fuchsia-500/50',
  red: 'focus-visible:ring-red-500/50',
};

/** Dashboard-style KPI tile (`kpi-accent-card` + vertical layout). */
@Component({
  selector: 'app-statistics-card',
  standalone: true,
  imports: [NgTemplateOutlet, MatIconModule, RouterLink],
  styleUrl: './statistics-card.component.scss',
  template: `
    @if (link()) {
      <a
        [routerLink]="link()"
        [class]="shellClasses(true)"
      >
        <ng-container *ngTemplateOutlet="body" />
      </a>
    } @else {
      <div [class]="shellClasses(false)">
        <ng-container *ngTemplateOutlet="body" />
      </div>
    }

    <ng-template #body>
      <div class="flex items-center justify-between mb-3 gap-2 shrink-0">
        <div
          class="w-10 h-10 rounded-lg icon-tile icon-tile--md shrink-0"
          [style.background]="resolvedIconBg()"
        >
          <mat-icon [style.color]="resolvedIconColor()">{{ icon() }}</mat-icon>
        </div>
        <div class="flex items-center gap-1 shrink-0 min-w-0">
          <ng-content select="[kpi-header]" />
          @if (link() && showChevron()) {
            <mat-icon
              class="!text-base transition-transform group-hover:translate-x-0.5"
              style="color: var(--text-muted);"
              >chevron_right</mat-icon
            >
          }
          @if (trend() !== undefined && trend() !== null) {
            <span
              class="text-[10px] font-semibold px-2 py-0.5 rounded-full"
              [class]="trend()! >= 0 ? 'bg-green-500/20 text-green-400' : 'bg-red-500/20 text-red-400'"
            >
              {{ trend()! >= 0 ? '+' : '' }}{{ trend() }}%
            </span>
          }
        </div>
      </div>
      <div class="kpi-card-body">
        @if (loading()) {
          <div class="h-9 w-24 rounded animate-pulse mb-2" style="background: var(--bg-input);"></div>
        } @else {
          <p class="text-3xl font-bold tabular-nums" [style.color]="valueColor() || 'var(--text-primary)'">
            {{ value() }}
          </p>
        }
        @if (label()) {
          <p class="text-xs font-medium mt-1 leading-snug" style="color: var(--text-primary);">{{ label() }}</p>
        }
        @if (resolvedHint()) {
          <p class="text-[10px] mt-0.5 leading-snug" style="color: var(--text-muted);">{{ resolvedHint() }}</p>
        }
      </div>
      <div class="kpi-card-footer">
        <div
          class="kpi-card-progress-track"
          [class.kpi-card-progress-track--empty]="!hasProgressBar()"
        >
          <div
            class="h-full rounded-full transition-all duration-700"
            [style.width.%]="progressBarWidth()"
            [style.background]="progressColor()"
          ></div>
        </div>
      </div>
    </ng-template>
  `,
})
export class StatisticsCardComponent {
  readonly icon = input('bar_chart');
  readonly label = input('');
  readonly value = input<string | number>('0');
  readonly hint = input('');
  /** @deprecated Use `hint`. */
  readonly subtitle = input('');
  readonly trend = input<number | undefined>();
  readonly tone = input<KpiTone>('cyan');
  readonly iconBg = input('');
  readonly iconColor = input('');
  readonly valueColor = input('');
  readonly progressPct = input<number | null | undefined>();
  readonly link = input<string | string[] | null | undefined>();
  readonly showChevron = input(true);
  readonly loading = input(false);

  readonly resolvedHint = computed(() => (this.hint() || this.subtitle() || '').trim());

  readonly resolvedIconBg = computed(() => this.iconBg()?.trim() || TONE_ICON_BG[this.tone()]);

  readonly resolvedIconColor = computed(() => this.iconColor()?.trim() || TONE_ICON_COLOR[this.tone()]);

  readonly progressColor = computed(() => TONE_PROGRESS[this.tone()]);

  readonly progressBarWidth = computed(() => {
    const p = this.progressPct();
    if (p === undefined || p === null || Number.isNaN(p)) return 0;
    return Math.min(100, Math.max(0, p));
  });

  readonly hasProgressBar = computed(() => {
    const p = this.progressPct();
    return p !== undefined && p !== null && !Number.isNaN(p);
  });

  shellClasses(linked: boolean): string {
    const base = `kpi-card-shell kpi-accent-card kpi-accent-card--${this.tone()} rounded-xl p-5 flex flex-col transition-all duration-200`;
    if (linked) {
      return `${base} group no-underline text-left outline-none focus-visible:ring-2 ${FOCUS_RING[this.tone()]} block`;
    }
    return `${base} block`;
  }
}
