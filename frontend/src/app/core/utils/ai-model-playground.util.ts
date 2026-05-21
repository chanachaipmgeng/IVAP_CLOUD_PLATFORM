import { AIModelListItem } from '../models';

/** Map ``AIModel.model_type`` to Playground algorithm selector value. */
export function playgroundAlgorithmForModel(model: Pick<AIModelListItem, 'model_type'>): string {
  const t = (model.model_type ?? '').toLowerCase();
  if (t.includes('insight') || t.includes('face')) {
    return 'insightface';
  }
  return 'yolov8';
}

export function canTestModelInPlayground(model: AIModelListItem): boolean {
  if (!model.is_active) return false;
  const path = (model.file_path ?? '').trim();
  return path.length > 0;
}

export function formatModelMap50(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return '—';
  return `${(value * 100).toFixed(1)}%`;
}

export function weightFileLabel(filePath: string | null | undefined): string {
  if (!filePath?.trim()) return '—';
  const p = filePath.trim();
  const leaf = p.split('/').pop() ?? p;
  return leaf.length > 48 ? `${leaf.slice(0, 45)}…` : leaf;
}
