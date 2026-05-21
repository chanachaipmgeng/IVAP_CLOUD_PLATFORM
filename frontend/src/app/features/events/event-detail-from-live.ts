import { EventResponse } from '../../core/models';
import type { AlarmRowItem } from '../../core/stores/alarm.store';

const UUID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

/** True when the id came from the events table (not a synthetic live-* key). */
export function isPersistedEventId(id: number | string): boolean {
  return typeof id === 'string' && UUID_RE.test(id.trim());
}

/** Map notification / alarm store row → `EventResponse` for the detail dialog. */
export function eventResponseFromAlarmRow(row: AlarmRowItem, companyId: string): EventResponse {
  const id = String(row.id);
  const pipelineId = row.pipeline_id?.trim() ?? '';
  return {
    id: isPersistedEventId(id) ? id : `live-${pipelineId || 'unknown'}-${row.at.getTime()}`,
    pipeline_id: pipelineId,
    camera_id: row.camera_id,
    company_id: companyId,
    event_type: row.event_type,
    payload: row.payload,
    snapshot_url: row.snapshot_url,
    clip_url: row.clip_url,
    confidence: row.confidence,
    status: 'pending',
    handled_by: null,
    handled_at: null,
    created_at: row.at.toISOString(),
  };
}

/** สร้าง `EventResponse` สำหรับเปิด `EventDetailDialog` จากอีเวนต์สด (WebSocket) ที่ยังไม่มี id จาก DB */
export function eventResponseFromLivePayload(
  args: {
    pipeline_id: string;
    event_type: string;
    confidence: number | null;
    snapshot_url: string | null;
    clip_url: string | null;
    payload: Record<string, unknown> | null;
    camera_id: string | null;
    company_id: string;
    at: Date;
  },
): EventResponse {
  return {
    id: `live-${args.pipeline_id}-${args.at.getTime()}`,
    pipeline_id: args.pipeline_id,
    camera_id: args.camera_id,
    company_id: args.company_id,
    event_type: args.event_type,
    payload: args.payload,
    snapshot_url: args.snapshot_url,
    clip_url: args.clip_url,
    confidence: args.confidence,
    status: 'pending',
    handled_by: null,
    handled_at: null,
    created_at: args.at.toISOString(),
  };
}
