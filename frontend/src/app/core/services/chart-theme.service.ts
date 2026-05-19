import { Injectable } from '@angular/core';
import type { EChartsOption } from 'echarts';

/**
 * Shared ECharts colors / tooltip / axis styles for Cyber Dark SOC dashboards.
 * Use from Dashboard, Analytics, and any future charts for visual consistency.
 */
@Injectable({ providedIn: 'root' })
export class ChartThemeService {
  readonly tooltipBg = '#141b2d';
  readonly tooltipBorder = '#1e293b';
  readonly tooltipText = '#e2e8f0';
  readonly axisLine = '#1e293b';
  readonly axisLabel = '#64748b';
  readonly splitLine = '#1e293b';
  readonly nameText = '#64748b';
  readonly labelMuted = '#94a3b8';
  readonly seriesCyan = '#06b6d4';
  readonly seriesPurple = '#8b5cf6';
  readonly emphasisShadow = 'rgba(6,182,212,0.5)';
  /** Primary palette for multi-series / pie slices (same order as previous inline arrays). */
  readonly palette = ['#06b6d4', '#8b5cf6', '#f59e0b', '#10b981', '#ef4444', '#ec4899'] as const;

  /** Status-specific colors for event handling states. */
  readonly statusColors: Record<string, string> = {
    pending: '#f59e0b',
    handled: '#10b981',
    dismissed: '#64748b',
  };

  /** Bar gradient (cyan → purple) used on dashboard event-by-day chart. */
  readonly barGradient = {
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

  tooltipAxis(): NonNullable<EChartsOption['tooltip']> {
    return {
      trigger: 'axis',
      backgroundColor: this.tooltipBg,
      borderColor: this.tooltipBorder,
      textStyle: { color: this.tooltipText },
    };
  }

  tooltipItem(): NonNullable<EChartsOption['tooltip']> {
    return {
      trigger: 'item',
      backgroundColor: this.tooltipBg,
      borderColor: this.tooltipBorder,
      textStyle: { color: this.tooltipText },
    };
  }

  xAxisCategory(data: string[], opts?: { axisLabelFormatter?: string }): NonNullable<EChartsOption['xAxis']> {
    return {
      type: 'category',
      data,
      axisLine: { lineStyle: { color: this.axisLine } },
      axisLabel: { color: this.axisLabel, ...(opts?.axisLabelFormatter ? { formatter: opts.axisLabelFormatter } : {}) },
    };
  }

  yAxisValue(name: string): NonNullable<EChartsOption['yAxis']> {
    return {
      type: 'value',
      name,
      axisLine: { lineStyle: { color: this.axisLine } },
      axisLabel: { color: this.axisLabel },
      splitLine: { lineStyle: { color: this.splitLine, type: 'dashed' } },
      nameTextStyle: { color: this.nameText },
    };
  }

  /** Common pie series label + emphasis (merge into each pie `series[0]`). */
  pieSeriesChrome(): { label: object; emphasis: object } {
    return {
      label: { show: true, color: this.labelMuted, fontSize: 10 },
      emphasis: { itemStyle: { shadowBlur: 20, shadowColor: this.emphasisShadow } },
    };
  }
}
