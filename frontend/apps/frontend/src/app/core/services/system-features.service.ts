/**
 * ``SystemFeaturesService`` — reactive runtime feature-flag snapshot.
 *
 * Loads ``GET /system/features`` once at first use and caches the result as
 * a signal so any component can read flags (e.g. ``mediamtx_publish``) to
 * pick sensible defaults without hard-coding them at build time.
 *
 * The cached value seeds with the documented *safe defaults* (everything
 * OFF except the always-on background jobs) so consumers never see
 * ``undefined`` before the HTTP round-trip completes.
 */
import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Observable, of } from 'rxjs';
import { catchError, tap } from 'rxjs/operators';

import { environment } from '../../../environments/environment';

export interface SystemFeatures {
  mediamtx_publish: boolean;
  hw_decode: boolean;
  inference_backend: string;
  kafka_broker: boolean;
  clickhouse_analytics: boolean;
  events_partition_maintenance: boolean;
  heatmap_mv_refresh: boolean;
  client_bbox_overlay: boolean;
  data_export_worker: boolean;
  sso_login: boolean;
  ai_studio: boolean;
  face_recognition: boolean;
  training: boolean;
  sms_gateway: boolean;
  rbac_auth: boolean;
  data_integration: boolean;
  integration_s3_media: boolean;
  pwa: boolean;
  web_push: boolean;
  vapid_public_key: string | null;
  access_token_expire_minutes: number;
  refresh_token_enabled: boolean;
  default_session_idle_timeout_minutes: number;
  default_session_idle_warning_lead_minutes: number;
}

const DEFAULT_FEATURES: SystemFeatures = {
  mediamtx_publish: false,
  hw_decode: false,
  inference_backend: 'local',
  kafka_broker: false,
  clickhouse_analytics: false,
  events_partition_maintenance: true,
  heatmap_mv_refresh: true,
  client_bbox_overlay: true,
  data_export_worker: true,
  sso_login: false,
  ai_studio: true,
  face_recognition: true,
  training: true,
  sms_gateway: false,
  rbac_auth: true,
  data_integration: true,
  integration_s3_media: false,
  pwa: false,
  web_push: false,
  vapid_public_key: null,
  access_token_expire_minutes: 30,
  refresh_token_enabled: true,
  default_session_idle_timeout_minutes: 15,
  default_session_idle_warning_lead_minutes: 1,
};

@Injectable({ providedIn: 'root' })
export class SystemFeaturesService {
  private http = inject(HttpClient);
  private readonly _features = signal<SystemFeatures>({ ...DEFAULT_FEATURES });
  private readonly _loaded = signal(false);

  /** Reactive feature-flag snapshot for templates / effects. */
  readonly features = computed(() => this._features());
  readonly loaded = computed(() => this._loaded());

  /** Convenience flags for the most common consumers. */
  readonly mediamtxPublish = computed(() => this._features().mediamtx_publish);
  readonly clientBboxOverlay = computed(() => this._features().client_bbox_overlay);
  readonly ssoLogin = computed(() => this._features().sso_login);
  readonly dataIntegration = computed(() => this._features().data_integration);
  readonly pwa = computed(() => this._features().pwa);
  readonly webPush = computed(() => this._features().web_push);

  /** Trigger a refresh; safe to call multiple times. */
  refresh(): Observable<SystemFeatures> {
    return this.http
      .get<SystemFeatures>(`${environment.apiUrl}/system/features`)
      .pipe(
        tap((next) => {
          if (next && typeof next === 'object') {
            this._features.set({ ...DEFAULT_FEATURES, ...next });
            this._loaded.set(true);
          }
        }),
        catchError(() => of({ ...DEFAULT_FEATURES })),
      );
  }

  /** Load on first call only. */
  ensureLoaded(): void {
    if (this._loaded()) return;
    this.refresh().subscribe();
  }

  /**
   * Forget the cached snapshot and fall back to safe defaults.
   *
   * Called on logout so a subsequent login on the same browser re-fetches the
   * (possibly different) tenant's feature_overrides instead of reusing stale
   * per-tenant flags.
   */
  reset(): void {
    this._features.set({ ...DEFAULT_FEATURES });
    this._loaded.set(false);
  }
}
