import type { EChartsOption } from 'echarts';
import type { TranslateService } from '@ngx-translate/core';
import type { ChartThemeService } from '../services/chart-theme.service';
import type {
  DetectionLabelCount,
  EventsByDay,
  EventsByDayAndType,
  EventsByDowHour,
  EventsByType,
  HourlyDistribution,
  TopPipeline,
} from '../services/dashboard.service';
import { translateDetectionLabel } from './event-display';
import { translateEventType } from './event-type-label';

export function topPipelineBarLabel(row: TopPipeline, translate: TranslateService): string {
  const pipe =
    row.pipeline_name?.trim() ||
    row.model_name?.trim() ||
    translate.instant('DASHBOARD.CHART_TOP_PIPELINES_FALLBACK');
  return `${row.camera_name}\n${pipe}`;
}

export function topPipelineTooltip(row: TopPipeline, translate: TranslateService): string {
  const pipe =
    row.pipeline_name?.trim() ||
    row.model_name?.trim() ||
    translate.instant('DASHBOARD.CHART_TOP_PIPELINES_FALLBACK');
  const model = row.model_name?.trim();
  const lines = [row.camera_name, pipe];
  if (model && model !== pipe) {
    lines.push(model);
  }
  return lines.join(' · ');
}

export function buildDowHourHeatmapOptions(
  rows: EventsByDowHour[],
  chartTheme: ChartThemeService,
  translate: TranslateService,
): EChartsOption {
  const t = chartTheme;
  const matrix: number[][] = Array.from({ length: 7 }, () => Array(24).fill(0));
  for (const r of rows) {
    if (r.dow >= 0 && r.dow < 7 && r.hour >= 0 && r.hour < 24) {
      matrix[r.dow][r.hour] = r.count;
    }
  }
  let maxVal = 1;
  const heatData: [number, number, number][] = [];
  for (let d = 0; d < 7; d++) {
    for (let h = 0; h < 24; h++) {
      const v = matrix[d][h];
      if (v > maxVal) maxVal = v;
      heatData.push([h, d, v]);
    }
  }
  const hours = Array.from({ length: 24 }, (_, i) => String(i).padStart(2, '0'));
  const dowLabels = [0, 1, 2, 3, 4, 5, 6].map((d) =>
    translate.instant(`ANALYTICS_PAGE.DOW_${d}`),
  );
  const tip = translate;
  return {
    tooltip: {
      ...t.tooltipItem(),
      position: 'top',
      formatter: (params: unknown) => {
        const raw = (params as { value?: [number, number, number] }).value ?? [0, 0, 0];
        const hour = raw[0];
        const dow = raw[1];
        const cnt = raw[2];
        const dowL = tip.instant(`ANALYTICS_PAGE.DOW_${dow}`);
        return tip.instant('ANALYTICS_PAGE.HEATMAP_TOOLTIP', {
          dow: dowL,
          hour: String(hour).padStart(2, '0'),
          count: cnt,
        });
      },
    },
    grid: { height: '58%', top: '8%', left: '10%', right: '6%' },
    xAxis: {
      type: 'category',
      data: hours,
      splitArea: { show: true },
      axisLine: { lineStyle: { color: t.axisLine } },
      axisLabel: { color: t.axisLabel, fontSize: 9 },
    },
    yAxis: {
      type: 'category',
      data: dowLabels,
      splitArea: { show: true },
      axisLine: { lineStyle: { color: t.axisLine } },
      axisLabel: { color: t.axisLabel, fontSize: 10 },
    },
    visualMap: {
      min: 0,
      max: maxVal,
      calculable: true,
      orient: 'horizontal',
      left: 'center',
      bottom: '2%',
      inRange: { color: [t.tooltipBg, t.seriesCyan] },
      textStyle: { color: t.axisLabel },
    },
    series: [
      {
        name: translate.instant('DASHBOARD.CHART_Y_EVENTS'),
        type: 'heatmap',
        data: heatData,
        label: { show: false },
        emphasis: {
          itemStyle: { shadowBlur: 10, shadowColor: 'rgba(6, 182, 212, 0.45)' },
        },
      },
    ],
  };
}

export function buildTopPipelinesChartOptions(
  data: TopPipeline[],
  chartTheme: ChartThemeService,
  translate: TranslateService,
): EChartsOption {
  const t = chartTheme;
  const colors = [...t.palette];
  const tip = translate;
  if (!data.length) {
    return {};
  }
  const top = [...data].sort((a, b) => b.count - a.count).slice(0, 5);
  const sorted = [...top].sort((a, b) => a.count - b.count);
  const categories = sorted.map((d) => topPipelineBarLabel(d, translate));
  const rowsByLabel = new Map(sorted.map((d) => [topPipelineBarLabel(d, translate), d]));
  const values = sorted.map((d) => d.count);
  return {
    tooltip: {
      ...t.tooltipAxis(),
      formatter: (params: unknown) => {
        const p = params as { name?: string; value?: number };
        const row = rowsByLabel.get(p.name ?? '');
        const title = row ? topPipelineTooltip(row, translate) : (p.name ?? '');
        return tip.instant('DASHBOARD.CHART_TOP_PIPELINES_TOOLTIP', {
          label: title,
          count: p.value ?? 0,
        });
      },
    },
    grid: { left: '34%', right: '12%', bottom: '10%', top: '8%' },
    xAxis: {
      type: 'value',
      axisLabel: { color: t.axisLabel },
      axisLine: { lineStyle: { color: t.axisLine } },
      splitLine: { lineStyle: { color: 'rgba(148,163,184,0.1)' } },
    },
    yAxis: {
      type: 'category',
      data: categories,
      axisLabel: {
        color: t.axisLabel,
        fontSize: 10,
        lineHeight: 14,
        width: 120,
        overflow: 'truncate',
      },
      axisLine: { lineStyle: { color: t.axisLine } },
    },
    series: [
      {
        type: 'bar',
        data: values.map((v, i) => ({
          value: v,
          itemStyle: {
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 1,
              y2: 0,
              colorStops: [
                { offset: 0, color: colors[(i + 2) % colors.length] + '33' },
                { offset: 1, color: colors[(i + 2) % colors.length] },
              ],
            },
            borderRadius: [0, 4, 4, 0],
          },
        })),
        barWidth: '55%',
        label: { show: true, position: 'right', color: t.axisLabel, fontSize: 11 },
      },
    ],
  };
}

export function buildHourlyChartOptions(
  data: HourlyDistribution[],
  chartTheme: ChartThemeService,
  translate: TranslateService,
): EChartsOption {
  const t = chartTheme;
  const hourMap = new Map<number, number>();
  for (const d of data) hourMap.set(d.hour, d.count);
  const hours = Array.from({ length: 24 }, (_, i) => i);
  const counts = hours.map((h) => hourMap.get(h) ?? 0);
  const labels = hours.map((h) => String(h).padStart(2, '0') + ':00');
  const maxCount = Math.max(1, ...counts);
  const tip = translate;

  return {
    tooltip: {
      ...t.tooltipAxis(),
      formatter: (params: unknown) => {
        const p = params as { name?: string; value?: number };
        return tip.instant('DASHBOARD.CHART_HOURLY_TOOLTIP', {
          hour: p.name ?? '',
          count: p.value ?? 0,
        });
      },
    },
    grid: { left: '8%', right: '5%', bottom: '12%', top: '10%' },
    xAxis: {
      type: 'category',
      data: labels,
      axisLabel: { color: t.axisLabel, fontSize: 10, interval: 1 },
      axisLine: { lineStyle: { color: t.axisLine } },
    },
    yAxis: {
      type: 'value',
      axisLabel: { color: t.axisLabel },
      axisLine: { lineStyle: { color: t.axisLine } },
      splitLine: { lineStyle: { color: 'rgba(148,163,184,0.1)' } },
    },
    series: [
      {
        type: 'bar',
        data: counts.map((v) => ({
          value: v,
          itemStyle: {
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                {
                  offset: 0,
                  color: v >= maxCount * 0.8 ? 'rgba(239,68,68,0.9)' : 'rgba(6,182,212,0.8)',
                },
                {
                  offset: 1,
                  color: v >= maxCount * 0.8 ? 'rgba(239,68,68,0.2)' : 'rgba(6,182,212,0.15)',
                },
              ],
            },
            borderRadius: [4, 4, 0, 0],
          },
        })),
        barWidth: '60%',
      },
    ],
  };
}

interface DayTypeSeriesInput {
  dailyData: EventsByDay[];
  typeData: EventsByType[];
  dayAndTypeData?: EventsByDayAndType[];
};

function buildStackedDayTypeValues(
  { dailyData, typeData, dayAndTypeData }: DayTypeSeriesInput,
): { dates: string[]; eventTypes: string[]; valuesByType: Map<string, number[]> } | null {
  if (!dailyData.length || !typeData.length) {
    return null;
  }
  const dates = dailyData.map((d) => d.date);
  const eventTypes = typeData.map((et) => et.event_type);
  const useDayAndType = (dayAndTypeData?.length ?? 0) > 0;
  const dayTypeLookup = new Map<string, number>();
  if (useDayAndType && dayAndTypeData) {
    for (const row of dayAndTypeData) {
      dayTypeLookup.set(`${row.date}|${row.event_type}`, row.count);
    }
  }
  const totalsByType = typeData.reduce((acc, d) => acc + d.count, 0) || 1;
  const valuesByType = new Map<string, number[]>();
  for (const et of eventTypes) {
    let data: number[];
    if (useDayAndType) {
      data = dates.map((date) => dayTypeLookup.get(`${date}|${et}`) ?? 0);
    } else {
      const ratio = (typeData.find((x) => x.event_type === et)?.count ?? 0) / totalsByType;
      data = dailyData.map((d) => Math.round(d.count * ratio));
    }
    valuesByType.set(et, data);
  }
  return { dates, eventTypes, valuesByType };
}

/** Dashboard — stacked bar by day and event type. */
export function buildStackedEventBarChartOptions(
  dailyData: EventsByDay[],
  typeData: EventsByType[],
  dayAndTypeData: EventsByDayAndType[],
  chartTheme: ChartThemeService,
  translate: TranslateService,
): EChartsOption {
  const t = chartTheme;
  const colors = [...t.palette];
  const yName = translate.instant('DASHBOARD.CHART_Y_EVENTS');
  const stacked = buildStackedDayTypeValues({ dailyData, typeData, dayAndTypeData });
  if (!stacked) {
    return {};
  }
  const { dates, eventTypes, valuesByType } = stacked;
  const xLabels = dates.map((d) => d.slice(5));
  const series = eventTypes.map((et, i) => ({
    name: translateEventType(translate, et),
    type: 'bar' as const,
    stack: 'total',
    emphasis: { focus: 'series' as const },
    data: valuesByType.get(et) ?? [],
    itemStyle: {
      color: colors[i % colors.length],
      borderRadius: i === eventTypes.length - 1 ? [4, 4, 0, 0] : 0,
    },
    barMaxWidth: 28,
  }));
  return {
    tooltip: { ...t.tooltipAxis(), trigger: 'axis' },
    legend: {
      data: eventTypes.map((et) => translateEventType(translate, et)),
      textStyle: { color: t.axisLabel, fontSize: 10 },
      bottom: 0,
      type: 'scroll',
    },
    grid: { left: '8%', right: '5%', bottom: '20%', top: '12%' },
    xAxis: t.xAxisCategory(xLabels),
    yAxis: t.yAxisValue(yName),
    series,
  };
}

/** Analytics — stacked area by day and event type. */
export function buildStackedAreaChartOptions(
  dailyData: EventsByDay[],
  typeData: EventsByType[],
  dayAndTypeData: EventsByDayAndType[] | undefined,
  chartTheme: ChartThemeService,
  translate: TranslateService,
): EChartsOption {
  const t = chartTheme;
  const colors = [...t.palette];
  const stacked = buildStackedDayTypeValues({ dailyData, typeData, dayAndTypeData });
  if (!stacked) {
    return {};
  }
  const { dates, eventTypes, valuesByType } = stacked;
  const series = eventTypes.map((et, i) => ({
    name: translateEventType(translate, et),
    type: 'line' as const,
    stack: 'total',
    smooth: true,
    areaStyle: { opacity: 0.35 },
    emphasis: { focus: 'series' as const },
    data: valuesByType.get(et) ?? [],
    lineStyle: { width: 1.5, color: colors[i % colors.length] },
    itemStyle: { color: colors[i % colors.length] },
  }));
  return {
    tooltip: { ...t.tooltipAxis(), trigger: 'axis' },
    legend: {
      data: eventTypes.map((et) => translateEventType(translate, et)),
      textStyle: { color: t.axisLabel, fontSize: 10 },
      bottom: 0,
      type: 'scroll',
    },
    grid: { left: '8%', right: '5%', bottom: '18%', top: '10%' },
    xAxis: t.xAxisCategory(dates),
    yAxis: t.yAxisValue(translate.instant('DASHBOARD.CHART_Y_EVENTS')),
    series,
  };
}

export function buildEventTypeDonutOptions(
  data: EventsByType[],
  chartTheme: ChartThemeService,
  translate: TranslateService,
  options?: { showPercent?: boolean },
): EChartsOption {
  const t = chartTheme;
  const colors = [...t.palette];
  const pieChrome = t.pieSeriesChrome();
  const labelFormatter = options?.showPercent ? '{b}: {c} ({d}%)' : '{b}: {c}';
  return {
    tooltip: t.tooltipItem(),
    series: [
      {
        type: 'pie',
        radius: ['45%', '70%'],
        data: data.map((d, i) => ({
          value: d.count,
          name: translateEventType(translate, d.event_type),
          itemStyle: { color: colors[i % colors.length] },
        })),
        label: { show: true, formatter: labelFormatter, ...pieChrome.label },
        emphasis: pieChrome.emphasis,
      },
    ],
  };
}

export function buildDetectionLabelBarOptions(
  data: DetectionLabelCount[],
  chartTheme: ChartThemeService,
  translate: TranslateService,
): EChartsOption {
  const t = chartTheme;
  const colors = [...t.palette];
  if (!data.length) {
    return {};
  }
  const sorted = [...data].sort((a, b) => a.count - b.count);
  const categories = sorted.map((d) => translateDetectionLabel(translate, d.label));
  const values = sorted.map((d) => d.count);
  return {
    tooltip: t.tooltipAxis(),
    grid: { left: '32%', right: '10%', bottom: '10%', top: '8%' },
    xAxis: {
      type: 'value',
      axisLabel: { color: t.axisLabel },
      axisLine: { lineStyle: { color: t.axisLine } },
      splitLine: { lineStyle: { color: 'rgba(148,163,184,0.1)' } },
    },
    yAxis: {
      type: 'category',
      data: categories,
      axisLabel: { color: t.axisLabel, fontSize: 11 },
      axisLine: { lineStyle: { color: t.axisLine } },
    },
    series: [
      {
        type: 'bar',
        data: values.map((v, i) => ({
          value: v,
          itemStyle: {
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 1,
              y2: 0,
              colorStops: [
                { offset: 0, color: colors[i % colors.length] + '33' },
                { offset: 1, color: colors[i % colors.length] },
              ],
            },
            borderRadius: [0, 4, 4, 0],
          },
        })),
        barWidth: '60%',
        label: { show: true, position: 'right', color: t.axisLabel, fontSize: 11 },
      },
    ],
  };
}
