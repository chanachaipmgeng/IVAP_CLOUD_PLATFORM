import { PipelineResponse } from '@app/core/models';

/** Readable pipeline label for filters (camera + model, not raw UUID). */
export function pipelineSelectLabel(p: PipelineResponse): string {
  const cam = (p.camera_name ?? '').trim() || 'Camera';
  const mod =
    (p.model_name ?? '').trim() || (p.model_type ?? '').trim() || 'Model';
  return `${cam} → ${mod}`;
}

export const EVENT_TABLE_COL_WIDTHS: Record<string, string> = {
  select: '48px',
  snapshot: '72px',
  summary: 'minmax(200px, 1.6fr)',
  confidence: '90px',
  status: '116px',
  pipeline: 'minmax(150px, 1fr)',
  created_at: '140px',
  actions: '120px',
};

export const EVENT_TABLE_COL_HEADER_KEYS: Record<string, string> = {
  snapshot: 'EVENTS.COL_SNAPSHOT',
  summary: 'EVENTS.COL_SUMMARY',
  confidence: 'EVENTS.COL_CONFIDENCE',
  status: 'EVENTS.COL_STATUS',
  pipeline: 'EVENTS.COL_PIPELINE',
  created_at: 'EVENTS.COL_TIME',
  actions: 'EVENTS.COL_ACTIONS',
};
