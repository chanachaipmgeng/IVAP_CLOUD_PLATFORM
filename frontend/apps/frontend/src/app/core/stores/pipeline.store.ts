import { computed, inject } from '@angular/core';
import { signalStore, withComputed, withMethods, withState, patchState } from '@ngrx/signals';

import { PipelineHealthResponse, PipelineResponse } from '../models';
import { PipelineService } from '../services/pipeline.service';

/**
 * Phase 7 plan — Pipeline SignalStore.
 *
 * รวม pipeline list + health badge cache เพื่อหลีกเลี่ยงการเรียก
 * `GET /pipelines` + `GET /pipelines/{id}/health` ซ้ำกันระหว่าง
 * pipelines list, video wall, face-monitor, dashboard live KPIs.
 *
 * คงรูปแบบ Signal-first ไม่ใช้ NgRx classic effects.
 */
interface PipelineState {
  items: PipelineResponse[];
  health: Record<string, PipelineHealthResponse>;
  loading: boolean;
  loadedAt: Date | null;
}

const initial: PipelineState = {
  items: [],
  health: {},
  loading: false,
  loadedAt: null,
};

const LIST_CACHE_TTL_MS = 15_000;

export const PipelineStore = signalStore(
  { providedIn: 'root' },
  withState(initial),
  withComputed((state) => ({
    running: computed(() => state.items().filter((p) => p.status === 'running').length),
    byId: computed(() => {
      const map: Record<string, PipelineResponse> = {};
      for (const p of state.items()) map[p.id] = p;
      return map;
    }),
    healthyCount: computed(() => {
      const m = state.health();
      let n = 0;
      for (const id in m) if (m[id]?.healthy) n += 1;
      return n;
    }),
    isListFresh: computed(() => {
      const t = state.loadedAt();
      return t !== null && Date.now() - t.getTime() < LIST_CACHE_TTL_MS;
    }),
  })),
  withMethods((store) => {
    const pipelines = inject(PipelineService);

    return {
      load(companyId?: string, force = false): void {
        if (!force && store.isListFresh()) return;
        patchState(store, { loading: true });
        pipelines.list(companyId).subscribe({
          next: (items) => patchState(store, { items, loading: false, loadedAt: new Date() }),
          error: () => patchState(store, { loading: false }),
        });
      },
      refreshHealth(ids: string[], companyId?: string): void {
        if (!ids.length) return;
        pipelines.getHealthBatch(ids, companyId).subscribe({
          next: (rows) => {
            patchState(store, (s) => {
              const next = { ...s.health };
              for (const r of rows) next[r.pipeline_id] = r;
              return { health: next };
            });
          },
          error: () => {
            /* keep stale health on transient error */
          },
        });
      },
      setStatus(id: string, status: PipelineResponse['status']): void {
        patchState(store, (s) => ({
          items: s.items.map((p) => (p.id === id ? { ...p, status } : p)),
        }));
      },
      upsert(p: PipelineResponse): void {
        patchState(store, (s: PipelineState) => {
          const idx = s.items.findIndex((x) => x.id === p.id);
          const next = idx >= 0 ? s.items.map((x, i) => (i === idx ? p : x)) : [...s.items, p];
          return { items: next };
        });
      },
      remove(id: string): void {
        patchState(store, (s: PipelineState) => {
          const { [id]: _drop, ...restHealth } = s.health;
          return { items: s.items.filter((p: PipelineResponse) => p.id !== id), health: restHealth };
        });
      },
      invalidate(): void {
        patchState(store, { loadedAt: null });
      },
    };
  }),
);
