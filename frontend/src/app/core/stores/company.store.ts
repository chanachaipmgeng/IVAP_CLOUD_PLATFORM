import { computed, inject } from '@angular/core';
import { signalStore, withComputed, withMethods, withState, patchState } from '@ngrx/signals';

import { CompanyResponse } from '../models';
import { CompanyService } from '../services/company.service';

/**
 * Phase 7 plan — Company SignalStore.
 *
 * superadmin หลายหน้า (companies, users, ai-models, observability) จำเป็นต้องรู้
 * “current company” + cached list. ก่อนหน้านี้แต่ละหน้าเรียก `companies/list` เอง
 * — บางครั้ง 3-4 รอบในเวลาใกล้กัน. SignalStore นี้แชร์ state ระหว่างหน้า.
 *
 * คงรูปแบบ Signal-first ไม่ใช้ NgRx classic.
 */
interface CompanyState {
  companies: CompanyResponse[];
  currentCompanyId: string | null;
  loading: boolean;
  loadedAt: Date | null;
}

const initial: CompanyState = {
  companies: [],
  currentCompanyId: null,
  loading: false,
  loadedAt: null,
};

const CACHE_TTL_MS = 60_000;

export const CompanyStore = signalStore(
  { providedIn: 'root' },
  withState(initial),
  withComputed((state) => ({
    activeCount: computed(() => state.companies().filter((c) => c.is_active).length),
    currentCompany: computed(() => {
      const id = state.currentCompanyId();
      if (!id) return null;
      return state.companies().find((c) => c.id === id) ?? null;
    }),
    isCacheFresh: computed(() => {
      const t = state.loadedAt();
      return t !== null && Date.now() - t.getTime() < CACHE_TTL_MS;
    }),
  })),
  withMethods((store) => {
    const companies = inject(CompanyService);

    return {
      load(force = false): void {
        if (!force && store.isCacheFresh()) return;
        patchState(store, { loading: true });
        companies.list().subscribe({
          next: (rows) => patchState(store, { companies: rows, loading: false, loadedAt: new Date() }),
          error: () => patchState(store, { loading: false }),
        });
      },
      setCurrent(id: string | null): void {
        patchState(store, { currentCompanyId: id });
      },
      upsert(company: CompanyResponse): void {
        patchState(store, (s) => {
          const idx = s.companies.findIndex((c) => c.id === company.id);
          const next = idx >= 0
            ? s.companies.map((c, i) => (i === idx ? company : c))
            : [...s.companies, company];
          return { companies: next };
        });
      },
      remove(id: string): void {
        patchState(store, (s) => ({ companies: s.companies.filter((c) => c.id !== id) }));
      },
      invalidate(): void {
        patchState(store, { loadedAt: null });
      },
    };
  }),
);
