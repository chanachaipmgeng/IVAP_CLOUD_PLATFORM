import type { EChartsOption } from 'echarts';

import { TrainingResultsCurve } from '@app/core/models';

export interface TrainingMetrics3DTheme {
  tooltipBg: string;
  tooltipBorder: string;
  tooltipText: string;
  axisLabel: string;
  labelMuted: string;
  palette: readonly string[];
}

interface Line3DPoint {
  value: [number, number, number];
  raw: number;
  epoch: number;
  metric: string;
}

function seriesMinMax(values: (number | null)[]): { min: number; max: number } | null {
  const nums = values.filter((v): v is number => v != null && Number.isFinite(v));
  if (!nums.length) return null;
  return { min: Math.min(...nums), max: Math.max(...nums) };
}

function normalizeValue(value: number, min: number, max: number): number {
  if (max === min) return 0.5;
  return (value - min) / (max - min);
}

/** Build a rotatable 3D line chart: X=epoch, Y=metric lane, Z=normalized value. */
export function buildTrainingMetrics3DChartOptions(
  curve: TrainingResultsCurve,
  theme: TrainingMetrics3DTheme,
): EChartsOption | null {
  if (!curve.series.length || !curve.epochs.length) return null;

  const line3DSeries = curve.series
    .map((s, idx) => {
      const range = seriesMinMax(s.values);
      if (!range) return null;

      const data: Line3DPoint[] = [];
      for (let i = 0; i < curve.epochs.length; i++) {
        const raw = s.values[i];
        if (raw == null || !Number.isFinite(raw)) continue;
        data.push({
          value: [curve.epochs[i], idx, normalizeValue(raw, range.min, range.max)],
          raw,
          epoch: curve.epochs[i],
          metric: s.name,
        });
      }

      if (!data.length) return null;

      return {
        name: s.name,
        type: 'line3D' as const,
        lineStyle: { width: 3, color: theme.palette[idx % theme.palette.length] },
        data,
      };
    })
    .filter((s): s is NonNullable<typeof s> => s != null);

  if (!line3DSeries.length) return null;

  const epochMin = Math.min(...curve.epochs);
  const epochMax = Math.max(...curve.epochs);
  const laneCount = curve.series.length;

  return {
    tooltip: {
      backgroundColor: theme.tooltipBg,
      borderColor: theme.tooltipBorder,
      textStyle: { color: theme.tooltipText },
      formatter: (params: unknown) => {
        const p = params as { data?: Line3DPoint };
        const d = p.data;
        if (!d) return '';
        return `${d.metric}<br/>epoch ${d.epoch}<br/>${d.raw.toFixed(4)}`;
      },
    },
    legend: {
      bottom: 0,
      type: 'scroll',
      textStyle: { color: theme.labelMuted, fontSize: 10 },
    },
    grid3D: {
      boxWidth: 140,
      boxDepth: Math.max(60, laneCount * 14),
      boxHeight: 80,
      viewControl: {
        autoRotate: true,
        autoRotateSpeed: 5,
        distance: 200,
        alpha: 24,
        beta: 36,
      },
      light: {
        main: { intensity: 1.15, shadow: true },
        ambient: { intensity: 0.45 },
      },
    },
    xAxis3D: {
      type: 'value',
      name: 'epoch',
      min: epochMin,
      max: epochMax,
      nameTextStyle: { color: theme.axisLabel, fontSize: 10 },
      axisLabel: { color: theme.axisLabel, fontSize: 10 },
    },
    yAxis3D: {
      type: 'value',
      name: 'metric',
      min: -0.5,
      max: laneCount - 0.5,
      nameTextStyle: { color: theme.axisLabel, fontSize: 10 },
      axisLabel: {
        color: theme.axisLabel,
        fontSize: 9,
        formatter: (value: number) => {
          const idx = Math.round(value);
          return curve.series[idx]?.name ?? '';
        },
      },
    },
    zAxis3D: {
      type: 'value',
      name: 'norm',
      min: 0,
      max: 1,
      nameTextStyle: { color: theme.axisLabel, fontSize: 10 },
      axisLabel: { color: theme.axisLabel, fontSize: 10 },
    },
    series: line3DSeries as EChartsOption['series'],
  };
}
