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

/** Map Redis/WebSocket detection payload → `EventResponse` for dashboard live feed. */
export function eventResponseFromWsRecord(
  ev: Record<string, unknown>,
  companyId: string,
  resolveCameraName?: (cameraId: string) => string | null | undefined,
): EventResponse | null {
  const eventType = String(ev['event_type'] ?? '').trim();
  if (!eventType || eventType.startsWith('PIPELINE_')) return null;

  const pid = String(ev['pipeline_id'] ?? '').trim();
  if (!pid) return null;

  const myCo = companyId.trim();
  const co = String(ev['company_id'] ?? myCo).trim();
  if (myCo && co && co !== myCo) return null;

  const ts =
    typeof ev['timestamp'] === 'string'
      ? (ev['timestamp'] as string)
      : new Date().toISOString();
  const ingestId = ev['ingest_id'] != null ? String(ev['ingest_id']).trim() : '';
  const dbId = ev['id'] != null ? String(ev['id']).trim() : '';
  const id =
    dbId && isPersistedEventId(dbId)
      ? dbId
      : ingestId || `live-${pid}-${new Date(ts).getTime()}`;

  const camId = ev['camera_id'] != null ? String(ev['camera_id']).trim() : '';
  const camera_name = camId && resolveCameraName ? resolveCameraName(camId)?.trim() || null : null;

  const confRaw = ev['confidence'];
  const confidence =
    typeof confRaw === 'number' ? confRaw : typeof confRaw === 'string' ? Number(confRaw) : null;
  const pl = ev['payload'];
  const payload =
    pl != null && typeof pl === 'object' ? (pl as Record<string, unknown>) : null;

  return {
    id,
    pipeline_id: pid,
    camera_id: camId || null,
    company_id: co || myCo,
    event_type: eventType,
    payload,
    snapshot_url: (ev['snapshot_url'] as string | null) ?? null,
    clip_url: (ev['clip_url'] as string | null) ?? null,
    confidence: Number.isFinite(confidence as number) ? (confidence as number) : null,
    status: String(ev['status'] ?? 'pending'),
    handled_by: null,
    handled_at: null,
    created_at: ts,
    camera_name,
  };
}
