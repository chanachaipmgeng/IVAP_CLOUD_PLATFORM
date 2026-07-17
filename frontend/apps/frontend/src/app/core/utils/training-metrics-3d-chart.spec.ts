import { describe, expect, it } from 'vitest';

import { buildTrainingMetrics3DChartOptions } from './training-metrics-3d-chart';

const theme = {
  tooltipBg: '#141b2d',
  tooltipBorder: '#1e293b',
  tooltipText: '#e2e8f0',
  axisLabel: '#64748b',
  labelMuted: '#94a3b8',
  palette: ['#06b6d4', '#8b5cf6', '#10b981'],
};

describe('buildTrainingMetrics3DChartOptions', () => {
  it('returns null when curve has no series', () => {
    expect(buildTrainingMetrics3DChartOptions({ epochs: [1], series: [] }, theme)).toBeNull();
  });

  it('builds line3D series from results curve', () => {
    const opts = buildTrainingMetrics3DChartOptions(
      {
        epochs: [1, 2],
        series: [
          { name: 'Train box loss', key: 'train/box_loss', values: [1.2, 0.8] },
          { name: 'mAP@0.5', key: 'metrics/mAP50(B)', values: [0.4, 0.62] },
        ],
      },
      theme,
    );
    expect(opts).not.toBeNull();
    expect(opts?.series).toHaveLength(2);
    expect((opts?.series as { type: string }[])[0].type).toBe('line3D');
    expect((opts?.series as { data: unknown[] }[])[0].data).toHaveLength(2);
  });
});
