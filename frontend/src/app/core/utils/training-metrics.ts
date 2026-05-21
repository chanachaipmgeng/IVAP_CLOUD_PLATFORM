/** Scalar validation metrics from Ultralytics (stored on ``TrainingJob.metrics`` JSONB). */

export interface TrainingScalarMetrics {
  map50: number | null;
  map50_95: number | null;
  precision: number | null;
  recall: number | null;
  fitness: number | null;
}

const SCALAR_KEY_ALIASES: Record<keyof TrainingScalarMetrics, string[]> = {
  map50: ['mAP50', 'metrics/mAP50(B)', 'metrics/mAP50'],
  map50_95: ['mAP50-95', 'metrics/mAP50-95(B)', 'metrics/mAP50-95'],
  precision: ['precision', 'metrics/precision(B)', 'metrics/precision'],
  recall: ['recall', 'metrics/recall(B)', 'metrics/recall'],
  fitness: ['fitness', 'metrics/fitness'],
};

function asNumber(value: unknown): number | null {
  if (typeof value === 'number' && Number.isFinite(value)) return value;
  return null;
}

function pickScalar(metrics: Record<string, unknown>, keys: string[]): number | null {
  for (const key of keys) {
    const v = asNumber(metrics[key]);
    if (v != null) return v;
  }
  return null;
}

/** Ignore internal worker payloads (per-class, confusion matrix). */
export function trainingMetricsScalarsOnly(
  metrics: Record<string, unknown> | null | undefined,
): Record<string, unknown> {
  if (!metrics) return {};
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(metrics)) {
    if (k.startsWith('__') && k.endsWith('__')) continue;
    out[k] = v;
  }
  return out;
}

export function extractTrainingScalars(
  metrics: Record<string, unknown> | null | undefined,
): TrainingScalarMetrics {
  const flat = trainingMetricsScalarsOnly(metrics);
  return {
    map50: pickScalar(flat, SCALAR_KEY_ALIASES.map50),
    map50_95: pickScalar(flat, SCALAR_KEY_ALIASES.map50_95),
    precision: pickScalar(flat, SCALAR_KEY_ALIASES.precision),
    recall: pickScalar(flat, SCALAR_KEY_ALIASES.recall),
    fitness: pickScalar(flat, SCALAR_KEY_ALIASES.fitness),
  };
}

export function hasTrainingScalars(metrics: Record<string, unknown> | null | undefined): boolean {
  const s = extractTrainingScalars(metrics);
  return (
    s.map50 != null ||
    s.map50_95 != null ||
    s.precision != null ||
    s.recall != null ||
    s.fitness != null
  );
}

/** Display ratio (0–1) or already-percent values as a percentage string. */
export function formatMetricPercent(value: number | null): string {
  if (value == null || Number.isNaN(value)) return '—';
  const pct = value <= 1 ? value * 100 : value;
  return `${pct.toFixed(1)}%`;
}

/** One-line summary for the training jobs table. */
export function formatTrainingMetricsShort(
  metrics: Record<string, unknown> | null | undefined,
): string {
  const s = extractTrainingScalars(metrics);
  const parts: string[] = [];
  if (s.map50 != null) parts.push(`mAP50 ${formatMetricPercent(s.map50)}`);
  if (s.map50_95 != null) parts.push(`mAP50-95 ${formatMetricPercent(s.map50_95)}`);
  if (s.precision != null) parts.push(`P ${formatMetricPercent(s.precision)}`);
  if (s.recall != null) parts.push(`R ${formatMetricPercent(s.recall)}`);
  return parts.length ? parts.join(' · ') : '—';
}
