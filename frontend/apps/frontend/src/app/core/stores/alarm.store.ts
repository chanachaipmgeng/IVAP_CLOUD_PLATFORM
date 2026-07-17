import { computed, inject } from '@angular/core';
import { signalStore, withComputed, withMethods, withState, patchState } from '@ngrx/signals';

import { EventService } from '../services/event.service';
import { EventResponse } from '../models';

/**
 * Phase 7 plan — Alarm SignalStore.
 *
 * เก็บ pending alarm count + latest events ที่ stream ผ่าน WebSocket รวมศูนย์ —
 * navbar badge, dashboard alarm wall, video-wall sidebar เคยดึงข้อมูลนี้ซ้ำกัน 3 ที่
 * ตอนนี้ inject ตัวเดียวกันได้ ไม่ต้องเปิด HTTP ซ้ำ.
 *
 * คงรูปแบบ Signal-first ของโครงการ (ไม่ใช่ classic NgRx effects/reducers).
 */
export interface AlarmRowItem {
  id: number | string;
  pipeline_id: string | null;
  event_type: string;
  confidence: number | null;
  at: Date;
  snapshot_url: string | null;
  clip_url: string | null;
  payload: Record<string, unknown> | null;
  camera_id: string | null;
  company_id: string | null;
}

interface AlarmState {
  pendingCount: number;
  latest: AlarmRowItem[];
  lastUpdatedAt: Date | null;
  loading: boolean;
}

const MAX_LATEST = 50;

const initialState: AlarmState = {
  pendingCount: 0,
  latest: [],
  lastUpdatedAt: null,
  loading: false,
};

export const AlarmStore = signalStore(
  { providedIn: 'root' },
  withState(initialState),
  withComputed((state) => ({
    hasUnhandled: computed(() => state.pendingCount() > 0),
    latestEventTypes: computed(() => {
      const seen = new Set<string>();
      for (const e of state.latest()) {
        if (e.event_type && !seen.has(e.event_type)) seen.add(e.event_type);
        if (seen.size >= 5) break;
      }
      return Array.from(seen);
    }),
  })),
  withMethods((store) => {
    const events = inject(EventService);

    return {
      refreshPendingCount(): void {
        patchState(store, { loading: true });
        events.getPendingCount().subscribe({
          next: ({ count }) => patchState(store, { pendingCount: count, loading: false, lastUpdatedAt: new Date() }),
          error: () => patchState(store, { loading: false }),
        });
      },
      incrementPending(by = 1): void {
        patchState(store, (s) => ({ pendingCount: Math.max(0, s.pendingCount + by) }));
      },
      decrementPending(by = 1): void {
        patchState(store, (s) => ({ pendingCount: Math.max(0, s.pendingCount - by) }));
      },
      resetPending(): void {
        patchState(store, { pendingCount: 0 });
      },
      pushLive(event: AlarmRowItem): void {
        patchState(store, (s) => ({
          latest: [event, ...s.latest].slice(0, MAX_LATEST),
          lastUpdatedAt: new Date(),
        }));
      },
      clearLatest(): void {
        patchState(store, { latest: [] });
      },
      /** เมื่อหน้า event มีการ handle event — ปรับ pendingCount + ปรับ status ใน latest */
      markHandled(eventId: string): void {
        patchState(store, (s) => ({
          pendingCount: Math.max(0, s.pendingCount - 1),
          latest: s.latest.filter((e) => String(e.id) !== eventId),
        }));
      },
      hydrateFromList(items: EventResponse[]): void {
        const mapped: AlarmRowItem[] = items.map((e) => ({
          id: e.id,
          pipeline_id: e.pipeline_id ?? null,
          event_type: e.event_type,
          confidence: e.confidence ?? null,
          at: new Date(e.created_at),
          snapshot_url: e.snapshot_url ?? null,
          clip_url: e.clip_url ?? null,
          payload: (e.payload as Record<string, unknown>) ?? null,
          camera_id: e.camera_id ?? null,
          company_id: e.company_id ?? null,
        }));
        patchState(store, { latest: mapped.slice(0, MAX_LATEST), lastUpdatedAt: new Date() });
      },
    };
  }),
);
