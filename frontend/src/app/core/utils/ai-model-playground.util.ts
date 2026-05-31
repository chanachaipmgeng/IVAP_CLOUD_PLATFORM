import { AIModelListItem } from '../models';
import { BadgeStatus } from '../../shared/components/app-badge/app-badge.component';

/** Map ``AIModel.model_type`` to Playground algorithm selector value. */
export function playgroundAlgorithmForModel(model: Pick<AIModelListItem, 'model_type'>): string {
  const t = (model.model_type ?? '').toLowerCase();
  if (t.includes('insight') || t.includes('face')) {
    return 'insightface';
  }
  return 'yolov8';
}

export function canTestModelInPlayground(model: AIModelListItem): boolean {
  if (model.runtime_ready != null) {
    return model.runtime_ready;
  }
  if (!model.is_active) return false;
  const path = (model.file_path ?? '').trim();
  if (!path.length) return false;
  if (model.file_exists === false) {
    const t = (model.model_type ?? '').toLowerCase();
    if (!t.includes('insight') && !t.includes('face')) {
      return false;
    }
  }
  return true;
}

/** Readiness badge for company AI model list (distinct from catalog ``is_active``). */
export function modelReadinessBadge(model: AIModelListItem): {
  status: BadgeStatus;
  textKey: string;
} {
  if (!model.is_active) {
    return { status: 'offline', textKey: 'COMPANY_AI_MODELS.STATUS_OFF' };
  }
  if (model.runtime_ready) {
    return { status: 'success', textKey: 'COMPANY_AI_MODELS.BADGE_READY' };
  }
  const path = (model.file_path ?? '').trim();
  if (path && model.file_exists === false) {
    const t = (model.model_type ?? '').toLowerCase();
    if (!t.includes('insight') && !t.includes('face')) {
      return { status: 'error', textKey: 'COMPANY_AI_MODELS.BADGE_FILE_MISSING' };
    }
  }
  return { status: 'warning', textKey: 'COMPANY_AI_MODELS.BADGE_NOT_READY' };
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
