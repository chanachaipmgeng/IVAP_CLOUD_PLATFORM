/**
 * Phase 3.2 — ``ModelTypeService``.
 *
 * Loads the list of supported model_type descriptors from ``GET /model-types``
 * once at first use and caches them as a signal so any component that needs
 * to render a model_type ``mat-select`` can subscribe without round-trips.
 *
 * Falls back to the static ``BUILTIN_MODEL_TYPES`` list when the API errors,
 * so the UI never has empty dropdowns.
 */
import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Observable, of } from 'rxjs';
import { catchError, tap } from 'rxjs/operators';

import { environment } from '../../../environments/environment';
import { BUILTIN_MODEL_TYPES, ModelTypeOption } from '../constants/model-types';

@Injectable({ providedIn: 'root' })
export class ModelTypeService {
  private http = inject(HttpClient);
  private readonly _options = signal<ModelTypeOption[]>([...BUILTIN_MODEL_TYPES]);
  private readonly _loaded = signal(false);

  /** Reactive list of model_type options for templates. */
  readonly options = computed(() => this._options());

  /** Whether we've received a fresh list from the API. */
  readonly loaded = computed(() => this._loaded());

  /** Trigger a refresh; safe to call multiple times. */
  refresh(): Observable<ModelTypeOption[]> {
    return this.http
      .get<ModelTypeOption[]>(`${environment.apiUrl}/model-types`)
      .pipe(
        tap((rows) => {
          if (Array.isArray(rows) && rows.length > 0) {
            this._options.set(rows);
            this._loaded.set(true);
          }
        }),
        catchError(() => of(BUILTIN_MODEL_TYPES as ModelTypeOption[])),
      );
  }

  /** Convenience: load on first call only. */
  ensureLoaded(): void {
    if (this._loaded()) return;
    this.refresh().subscribe();
  }

  /** Resolve a descriptor by code or alias. */
  byCode(code: string): ModelTypeOption | undefined {
    const norm = (code || '').toLowerCase();
    return this._options().find(
      (o) => o.code.toLowerCase() === norm || o.aliases.map((a) => a.toLowerCase()).includes(norm),
    );
  }
}
