import { Injectable, isDevMode } from '@angular/core';
import {
  MissingTranslationHandler,
  MissingTranslationHandlerParams,
} from '@ngx-translate/core';

/**
 * Surfaces missing i18n keys instead of letting them silently render raw.
 *
 * - If a ``default`` interpolation param was supplied (``... | translate: {
 *   default: 'Fallback text' }``), that string is returned — ngx-translate has
 *   no built-in default, and several components already pass one.
 * - In dev: logs each missing key once (deduped) and returns a visible
 *   ``⟦key⟧`` marker so gaps are obvious while building, not in production.
 * - In prod: returns the bare key (unchanged from ngx-translate's default) to
 *   avoid surprising glyphs — the CI ``i18n:check`` gate is the real guard.
 *
 * Registered via ``provideMissingTranslationHandler`` in ``app.config.ts``.
 */
@Injectable()
export class IvapMissingTranslationHandler implements MissingTranslationHandler {
  private readonly warned = new Set<string>();

  handle(params: MissingTranslationHandlerParams): string {
    const key = params.key;
    const fallback = (params.interpolateParams as { default?: unknown } | undefined)
      ?.default;
    if (typeof fallback === 'string' && fallback.length > 0) {
      if (isDevMode()) this.warnOnce(key);
      return fallback;
    }
    if (isDevMode()) {
      this.warnOnce(key);
      return `⟦${key}⟧`;
    }
    return key;
  }

  private warnOnce(key: string): void {
    if (this.warned.has(key)) return;
    this.warned.add(key);
    // eslint-disable-next-line no-console
    console.warn(`[i18n] missing translation key: "${key}"`);
  }
}
