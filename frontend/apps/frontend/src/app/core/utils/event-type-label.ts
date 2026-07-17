import { TranslateService } from '@ngx-translate/core';

/**
 * Human-readable event type for charts and UI (matches API ``event_type`` strings).
 * Uses ``EVENT_TYPES.<code>`` when present, else ``EVENT_TYPES._other`` with a readable ``type``.
 */
export function translateEventType(translate: TranslateService, code: string | null | undefined): string {
  const c = String(code ?? '').trim();
  if (!c) {
    return translate.instant('EVENT_TYPES._empty');
  }
  const key = `EVENT_TYPES.${c}`;
  const t = translate.instant(key);
  if (t !== key) {
    return t;
  }
  const friendly = c.replace(/_/g, ' ');
  return translate.instant('EVENT_TYPES._other', { type: friendly });
}

/** Localized pipeline/event row status (``pending`` / ``handled`` / ``dismissed``). */
export function translateEventStatus(translate: TranslateService, status: string | null | undefined): string {
  const s = String(status ?? '').toLowerCase().trim();
  if (!s) {
    return translate.instant('EVENT_STATUS.unknown');
  }
  const key = `EVENT_STATUS.${s}`;
  const t = translate.instant(key);
  if (t !== key) {
    return t;
  }
  return translate.instant('EVENT_STATUS.unknown');
}
