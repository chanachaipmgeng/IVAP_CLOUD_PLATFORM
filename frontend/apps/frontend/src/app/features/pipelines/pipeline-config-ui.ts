/** UI helpers for pipeline `ai_config` badges on the list page. */

export type PipelineRoiKind = 'rect' | 'polygon' | null;

export function pipelineRoiKind(
  aiConfig: Record<string, unknown> | null | undefined,
): PipelineRoiKind {
  if (!aiConfig) return null;
  const poly = aiConfig['roi_polygon'];
  if (Array.isArray(poly) && poly.length >= 3) return 'polygon';
  const rect = aiConfig['roi_rect'];
  if (rect && typeof rect === 'object') return 'rect';
  return null;
}

export function pipelineHasSchedule(
  aiConfig: Record<string, unknown> | null | undefined,
): boolean {
  const s = aiConfig?.['schedule'] as Record<string, unknown> | undefined;
  return Boolean(s?.['enabled']);
}

export function pipelineFpsLabel(
  aiConfig: Record<string, unknown> | null | undefined,
): string | null {
  if (!aiConfig) return null;
  const target = aiConfig['target_fps'];
  const ai = aiConfig['ai_fps'];
  if (target == null && ai == null) return null;
  const t = target != null && !Number.isNaN(Number(target)) ? Number(target) : 12;
  const a = ai != null && !Number.isNaN(Number(ai)) ? Number(ai) : 6;
  return `${t}/${a}`;
}
