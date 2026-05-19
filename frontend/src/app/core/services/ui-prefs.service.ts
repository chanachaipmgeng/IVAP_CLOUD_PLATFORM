import { Injectable, computed, effect, signal } from '@angular/core';

export type TableDensity = 'comfortable' | 'compact';

export interface TableViewState {
  visibleColumns?: string[];
  sortActive?: string;
  sortDirection?: 'asc' | 'desc' | '';
  filters?: Record<string, unknown>;
  pageSize?: number;
}

export interface SavedView {
  id: string;
  name: string;
  state: TableViewState;
  createdAt: string;
}

const DENSITY_KEY = 'ivap.ui.density';
const VIEW_PREFIX = 'ivap.ui.view.';
const COLS_PREFIX = 'ivap.ui.cols.';

/**
 * Centralized user-preference storage for table density, column visibility,
 * sort, and saved views. All values are persisted to `localStorage` and
 * exposed through signals so consumers can react via `effect()` / templates.
 */
@Injectable({ providedIn: 'root' })
export class UiPrefsService {
  private readonly _density = signal<TableDensity>(this.readDensity());
  readonly density = this._density.asReadonly();
  readonly isCompact = computed(() => this._density() === 'compact');

  constructor() {
    effect(() => {
      const value = this._density();
      try {
        localStorage.setItem(DENSITY_KEY, value);
      } catch {
        /* ignore */
      }
      if (typeof document !== 'undefined') {
        document.documentElement.setAttribute('data-density', value);
      }
    });
  }

  setDensity(value: TableDensity): void {
    this._density.set(value);
  }

  toggleDensity(): void {
    this._density.update((d) => (d === 'compact' ? 'comfortable' : 'compact'));
  }

  /** Persisted visible-columns array for the given `tableId`. */
  getColumns(tableId: string): string[] | null {
    try {
      const raw = localStorage.getItem(COLS_PREFIX + tableId);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : null;
    } catch {
      return null;
    }
  }

  setColumns(tableId: string, columns: string[]): void {
    try {
      localStorage.setItem(COLS_PREFIX + tableId, JSON.stringify(columns));
    } catch {
      /* ignore quota */
    }
  }

  clearColumns(tableId: string): void {
    try {
      localStorage.removeItem(COLS_PREFIX + tableId);
    } catch {
      /* ignore */
    }
  }

  /** Saved-view CRUD per `tableId`. */
  listViews(tableId: string): SavedView[] {
    try {
      const raw = localStorage.getItem(VIEW_PREFIX + tableId);
      if (!raw) return [];
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  }

  saveView(tableId: string, name: string, state: TableViewState): SavedView {
    const list = this.listViews(tableId);
    const view: SavedView = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      name,
      state,
      createdAt: new Date().toISOString(),
    };
    list.push(view);
    try {
      localStorage.setItem(VIEW_PREFIX + tableId, JSON.stringify(list));
    } catch {
      /* ignore */
    }
    return view;
  }

  deleteView(tableId: string, viewId: string): void {
    const list = this.listViews(tableId).filter((v) => v.id !== viewId);
    try {
      localStorage.setItem(VIEW_PREFIX + tableId, JSON.stringify(list));
    } catch {
      /* ignore */
    }
  }

  private readDensity(): TableDensity {
    try {
      const raw = localStorage.getItem(DENSITY_KEY);
      return raw === 'compact' ? 'compact' : 'comfortable';
    } catch {
      return 'comfortable';
    }
  }
}
