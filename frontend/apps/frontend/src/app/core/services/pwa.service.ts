/**
 * PWA bootstrap — registers the Angular service worker when ``ENABLE_PWA`` /
 * ``features().pwa`` is on, and exposes a Web Push subscribe stub.
 *
 * Registration stays behind the runtime flag (default off). Push uses the
 * browser ``PushManager`` against the ngsw worker; payloads with a
 * ``notification`` object are shown by Angular's SW. Server-side VAPID
 * signing / broadcast is documented in ``docs/responsive.md`` (not wired).
 */
import { ApplicationRef, Injectable, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { filter, first, timeout } from 'rxjs/operators';

import { environment } from '../../../environments/environment';
import { SystemFeaturesService } from './system-features.service';

function urlBase64ToUint8Array(base64String: string): ArrayBuffer {
  const padding = '='.repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/');
  const raw = globalThis.atob(base64);
  const out = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
  return out.buffer;
}

@Injectable({ providedIn: 'root' })
export class PwaService {
  private readonly features = inject(SystemFeaturesService);
  private readonly appRef = inject(ApplicationRef);

  readonly registered = signal(false);
  readonly pushPermission = signal<NotificationPermission>(
    typeof Notification !== 'undefined' ? Notification.permission : 'default',
  );
  readonly pushSubscribed = signal(false);
  readonly lastError = signal<string | null>(null);

  /** Call once after app bootstrap (tenant or public shell). */
  async bootstrap(): Promise<void> {
    if (!environment.production || typeof navigator === 'undefined') return;
    if (!('serviceWorker' in navigator)) return;

    try {
      this.features.ensureLoaded();
      await firstValueFrom(
        this.features.refresh().pipe(timeout({ first: 8_000 })),
      ).catch(() => null);

      if (!this.features.features().pwa) {
        return;
      }

      await firstValueFrom(
        this.appRef.isStable.pipe(
          filter((s) => s),
          first(),
          timeout({ first: 30_000 }),
        ),
      ).catch(() => undefined);

      const reg = await navigator.serviceWorker.register('ngsw-worker.js', {
        scope: '/',
      });
      this.registered.set(!!reg);

      // Stub push handler: log payloads (ngsw also renders `notification` shapes).
      navigator.serviceWorker.addEventListener('message', (event) => {
        console.info('[pwa] sw message', event.data);
      });
    } catch (err) {
      this.lastError.set(err instanceof Error ? err.message : String(err));
    }
  }

  /** Request Notification permission + PushManager subscribe (stub wire-up). */
  async enableWebPush(): Promise<boolean> {
    if (!this.features.features().web_push) {
      this.lastError.set('web_push_disabled');
      return false;
    }
    const vapid = this.features.features().vapid_public_key?.trim();
    if (!vapid) {
      this.lastError.set('vapid_public_key_missing');
      return false;
    }
    if (!('serviceWorker' in navigator) || !('PushManager' in window)) {
      this.lastError.set('sw_push_unavailable');
      return false;
    }
    try {
      if (!this.registered()) {
        await this.bootstrap();
      }
      const permission = await Notification.requestPermission();
      this.pushPermission.set(permission);
      if (permission !== 'granted') {
        this.lastError.set('permission_denied');
        return false;
      }
      const reg = await navigator.serviceWorker.ready;
      const sub = await reg.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlBase64ToUint8Array(vapid),
      });
      this.pushSubscribed.set(!!sub);
      // Stub: persist subscription server-side in a follow-up endpoint.
      console.info('[pwa] push subscription', sub.toJSON());
      return true;
    } catch (err) {
      this.pushPermission.set(
        typeof Notification !== 'undefined' ? Notification.permission : 'denied',
      );
      this.lastError.set(err instanceof Error ? err.message : String(err));
      return false;
    }
  }
}
