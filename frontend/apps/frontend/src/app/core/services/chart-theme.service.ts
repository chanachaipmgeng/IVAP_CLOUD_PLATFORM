import { computed, inject, Injectable } from '@angular/core';
import type { EChartsOption } from 'echarts';
import { ThemeService } from './theme.service';

/**
 * Shared ECharts colors / tooltip / axis styles for dashboards.
 * Reads CSS variables so charts follow light/dark theme toggles.
 */
@Injectable({ providedIn: 'root' })
export class ChartThemeService {
  private themeService = inject(ThemeService);

  /** Bind in chart `computed` or call before rebuild so options refresh on theme toggle. */
  readonly themeEpoch = computed(() => this.themeService.theme());

  private css(name: string, fallback: string): string {
    if (typeof document === 'undefined') return fallback;
    const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return v || fallback;
  }

  get tooltipBg(): string {
    return this.css('--glass-bg-strong', '#141b2d');
  }
  get tooltipBorder(): string {
    return this.css('--border-color', '#1e293b');
  }
  get tooltipText(): string {
    return this.css('--text-primary', '#e2e8f0');
  }
  get axisLine(): string {
    return this.css('--border-color', '#1e293b');
  }
  get axisLabel(): string {
    return this.css('--text-muted', '#64748b');
  }
  get splitLine(): string {
    return this.css('--border-color', '#1e293b');
  }
  get nameText(): string {
    return this.css('--text-muted', '#64748b');
  }
  get labelMuted(): string {
    return this.css('--text-secondary', '#94a3b8');
  }
  get seriesCyan(): string {
    return this.css('--accent-cyan', '#06b6d4');
  }
  get seriesPurple(): string {
    return this.css('--accent-purple', '#8b5cf6');
  }
  get accentGreen(): string {
    return this.css('--accent-green', '#10b981');
  }
  get textMuted(): string {
    return this.css('--text-muted', '#64748b');
  }
  get emphasisShadow(): string {
    this.themeEpoch();
    return this.themeService.theme() === 'light'
      ? 'rgba(8, 145, 178, 0.35)'
      : 'rgba(6,182,212,0.5)';
  }

  get seriesMagenta(): string {
    return this.css('--accent-magenta', '#d946ef');
  }

  get palette(): readonly string[] {
    this.themeEpoch();
    return [
      this.seriesCyan,
      this.seriesPurple,
      this.seriesMagenta,
      this.css('--accent-orange', '#f59e0b'),
      this.css('--accent-green', '#10b981'),
      this.css('--accent-red', '#ef4444'),
      this.css('--accent-blue', '#3b82f6'),
    ];
  }

  get statusColors(): Record<string, string> {
    this.themeEpoch();
    return {
      pending: this.css('--accent-orange', '#f59e0b'),
      handled: this.css('--accent-green', '#10b981'),
      dismissed: this.css('--text-muted', '#64748b'),
    };
  }

  get barGradient(): object {
    return {
      type: 'linear' as const,
      x: 0,
      y: 0,
      x2: 0,
      y2: 1,
      colorStops: [
        { offset: 0, color: this.seriesCyan },
        { offset: 1, color: this.seriesPurple },
      ],
    };
  }

  tooltipAxis(): NonNullable<EChartsOption['tooltip']> {
    this.themeEpoch();
    return {
      trigger: 'axis',
      backgroundColor: this.tooltipBg,
      borderColor: this.tooltipBorder,
      textStyle: { color: this.tooltipText },
    };
  }

  tooltipItem(): NonNullable<EChartsOption['tooltip']> {
    this.themeEpoch();
    return {
      trigger: 'item',
      backgroundColor: this.tooltipBg,
      borderColor: this.tooltipBorder,
      textStyle: { color: this.tooltipText },
    };
  }

  xAxisCategory(data: string[], opts?: { axisLabelFormatter?: string }): NonNullable<EChartsOption['xAxis']> {
    this.themeEpoch();
    return {
      type: 'category',
      data,
      axisLine: { lineStyle: { color: this.axisLine } },
      axisLabel: {
        color: this.axisLabel,
        ...(opts?.axisLabelFormatter ? { formatter: opts.axisLabelFormatter } : {}),
      },
    };
  }

  yAxisValue(name: string): NonNullable<EChartsOption['yAxis']> {
    this.themeEpoch();
    return {
      type: 'value',
      name,
      axisLine: { lineStyle: { color: this.axisLine } },
      axisLabel: { color: this.axisLabel },
      splitLine: { lineStyle: { color: this.splitLine, type: 'dashed' } },
      nameTextStyle: { color: this.nameText },
    };
  }

  pieSeriesChrome(): { label: object; emphasis: object } {
    this.themeEpoch();
    return {
      label: { show: true, color: this.labelMuted, fontSize: 10 },
      emphasis: { itemStyle: { shadowBlur: 20, shadowColor: this.emphasisShadow } },
    };
  }
}
