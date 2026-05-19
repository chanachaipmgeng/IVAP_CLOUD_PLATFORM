import { EventResponse } from '../../core/models';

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
