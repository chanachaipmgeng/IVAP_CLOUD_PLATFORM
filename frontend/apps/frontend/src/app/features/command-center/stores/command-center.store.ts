import { computed, inject } from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState,
} from '@ngrx/signals';
import { forkJoin, Subscription } from 'rxjs';

import { CameraResponse, LocationResponse, PipelineResponse } from '@app/core/models';
import { EventCameraStats, EventResponse } from '@app/core/models/event.model';
import { CameraService } from '@app/core/services/camera.service';
import { EventService } from '@app/core/services/event.service';
import { LocationService } from '@app/core/services/location.service';
import { PipelineService } from '@app/core/services/pipeline.service';
import { WebSocketService } from '@app/core/services/websocket.service';
import {
  CgHealth,
  CgLayerToggles,
  CgLiveAlert,
  CgMapCamera,
  CgMapLocation,
  CgMode,
  CgRiskZone,
  riskColor,
  severityFromEvent,
} from '@app/features/command-center/models/command-center.models';

const MAX_ALERTS = 100;
const STATS_HOURS = 24;
const STATS_REFRESH_MS = 5 * 60 * 1000;
const DEFAULT_CENTER: [number, number] = [13.7563, 100.5018];

interface CommandCenterState {
  loading: boolean;
  mode: CgMode;
  cameras: CameraResponse[];
  locations: LocationResponse[];
  pipelines: PipelineResponse[];
  alerts: CgLiveAlert[];
  cameraStats: EventCameraStats[];
  pendingEvents: number;
  severityFilter: 'all' | 'critical' | 'warning' | 'info';
  layerToggles: CgLayerToggles;
  placingCameraId: string | null;
  activeIncident: CgLiveAlert | null;
  showIncidentPopup: boolean;
  showFocusOverlay: boolean;
  handlingIncident: boolean;
  flyTo: { lat: number; lng: number; zoom?: number; nonce: number } | null;
  clock: string;
}

const initialState: CommandCenterState = {
  loading: true,
  mode: 'normal',
  cameras: [],
  locations: [],
  pipelines: [],
  alerts: [],
  cameraStats: [],
  pendingEvents: 0,
  severityFilter: 'all',
  layerToggles: { heatmap: true, cameras: true, locations: true },
  placingCameraId: null,
  activeIncident: null,
  showIncidentPopup: false,
  showFocusOverlay: false,
  handlingIncident: false,
  flyTo: null,
  clock: '',
};

function hasGeo(c: {
  latitude?: number | null;
  longitude?: number | null;
}): c is { latitude: number; longitude: number } {
  return typeof c.latitude === 'number' && typeof c.longitude === 'number';
}

function mapAlert(
  e: EventResponse | Record<string, unknown>,
  cameras: CameraResponse[],
): CgLiveAlert {
  const row = e as Record<string, unknown>;
  const id = String(row['id'] ?? crypto.randomUUID());
  const eventType = String(row['event_type'] ?? 'event');
  const severity = severityFromEvent(
    (row['severity'] as string | undefined) ?? null,
    eventType,
  );
  const cameraId = (row['camera_id'] as string | null | undefined) ?? null;
  const pipelineId = (row['pipeline_id'] as string | null | undefined) ?? null;
  const cam = cameraId ? cameras.find((c) => c.id === cameraId) : undefined;
  const created =
    (row['created_at'] as string | undefined) ??
    (row['timestamp'] as string | undefined) ??
    new Date().toISOString();
  const time = new Date(created).toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
  });
  const cameraName =
    (row['camera_name'] as string | undefined) ?? cam?.name ?? cameraId ?? '—';
  return {
    id,
    severity,
    title: eventType,
    desc: cameraName,
    time,
    eventType,
    cameraId,
    pipelineId,
    lat: cam && hasGeo(cam) ? cam.latitude : null,
    lng: cam && hasGeo(cam) ? cam.longitude : null,
    snapshotUrl:
      (row['snapshot_thumbnail_url'] as string | null | undefined) ??
      (row['snapshot_url'] as string | null | undefined) ??
      null,
    clipUrl: (row['clip_url'] as string | null | undefined) ?? null,
    status: String(row['status'] ?? 'pending'),
  };
}

function riskLevelFromStats(s: EventCameraStats): CgRiskZone['level'] {
  if (s.critical > 0) return 'critical';
  if (s.warning > 0 || s.total >= 8) return 'warning';
  if (s.total >= 3) return 'moderate';
  return 'safe';
}

export const CommandCenterStore = signalStore(
  { providedIn: 'root' },
  withState(initialState),
  withComputed((state) => ({
    mapCameras: computed((): CgMapCamera[] => {
      const pipes = state.pipelines();
      const stats = state.cameraStats();
      return state.cameras().filter(hasGeo).map((c) => {
        const cam = c as CameraResponse & { latitude: number; longitude: number };
        const pipe =
          pipes.find((p) => p.camera_id === cam.id && p.status === 'running') ??
          pipes.find((p) => p.camera_id === cam.id);
        const stat = stats.find((s) => s.camera_id === cam.id);
        return {
          id: cam.id,
          name: cam.name,
          lat: cam.latitude,
          lng: cam.longitude,
          online:
            cam.connectivity_status === 'online' ||
            pipe?.status === 'running' ||
            cam.is_active,
          previewUrl: cam.preview_image_url ?? null,
          pipelineId: pipe?.id ?? null,
          pipelineStatus: pipe?.status ?? null,
          eventCount: stat?.total ?? 0,
          pendingCount: stat?.pending ?? 0,
        };
      });
    }),
    mapLocations: computed((): CgMapLocation[] =>
      state.locations().filter(hasGeo).map((l) => {
        const loc = l as LocationResponse & { latitude: number; longitude: number };
        return {
          id: loc.id,
          name: loc.name,
          lat: loc.latitude,
          lng: loc.longitude,
          address: loc.address,
        };
      }),
    ),
    unpinnedCameras: computed(() => state.cameras().filter((c) => !hasGeo(c))),
    filteredAlerts: computed(() => {
      const filter = state.severityFilter();
      const alerts = state.alerts();
      if (filter === 'all') return alerts;
      return alerts.filter((a) => a.severity === filter);
    }),
    /** Risk zones derived from real per-camera event stats (last 24h). */
    riskZones: computed((): CgRiskZone[] => {
      const cams = state.cameras().filter(hasGeo);
      const zones: CgRiskZone[] = [];
      for (const stat of state.cameraStats()) {
        const cam = cams.find((c) => c.id === stat.camera_id);
        if (!cam || stat.total === 0) continue;
        const geoCam = cam as CameraResponse & { latitude: number; longitude: number };
        const level = riskLevelFromStats(stat);
        zones.push({
          lat: geoCam.latitude,
          lng: geoCam.longitude,
          radius: 150 + Math.min(stat.total, 30) * 20,
          color: riskColor(level),
          level,
          label: cam.name,
        });
      }
      return zones;
    }),
    health: computed((): CgHealth => {
      const cams = state.cameras();
      const pipes = state.pipelines();
      const online = cams.filter(
        (c) => c.connectivity_status === 'online' || c.is_active,
      ).length;
      return {
        camerasTotal: cams.length,
        camerasOnline: online,
        camerasOffline: cams.length - online,
        pipelinesRunning: pipes.filter((p) => p.status === 'running').length,
        pipelinesError: pipes.filter((p) => p.status === 'error').length,
        pendingEvents: state.pendingEvents(),
      };
    }),
    mapCenter: computed((): [number, number] => {
      const withGeo = state.cameras().filter(hasGeo) as (CameraResponse & {
        latitude: number;
        longitude: number;
      })[];
      if (withGeo.length === 0) return DEFAULT_CENTER;
      const lat = withGeo.reduce((s, c) => s + c.latitude, 0) / withGeo.length;
      const lng = withGeo.reduce((s, c) => s + c.longitude, 0) / withGeo.length;
      return [lat, lng];
    }),
    incidentPipelineId: computed(() => state.activeIncident()?.pipelineId ?? null),
  })),
  withMethods((store) => {
    const camerasApi = inject(CameraService);
    const locationsApi = inject(LocationService);
    const pipelinesApi = inject(PipelineService);
    const eventsApi = inject(EventService);
    const ws = inject(WebSocketService);

    let eventsSub: Subscription | null = null;
    let statusSub: Subscription | null = null;
    let clockTimer: ReturnType<typeof setInterval> | null = null;
    let statsTimer: ReturnType<typeof setInterval> | null = null;

    const pushFlyTo = (lat: number, lng: number, zoom = 16) => {
      patchState(store, { flyTo: { lat, lng, zoom, nonce: Date.now() } });
    };

    const refreshStats = () => {
      eventsApi.getStatsByCamera(STATS_HOURS).subscribe({
        next: (res) => patchState(store, { cameraStats: res.items }),
      });
      eventsApi.getPendingCount().subscribe({
        next: ({ count }) => patchState(store, { pendingEvents: count }),
      });
    };

    const activateIncident = (alert: CgLiveAlert) => {
      patchState(store, {
        mode: 'incident',
        activeIncident: alert,
        showIncidentPopup: true,
      });
      if (alert.lat != null && alert.lng != null) {
        pushFlyTo(alert.lat, alert.lng, 16);
      }
    };

    return {
      init(): void {
        patchState(store, { loading: true });
        const since = new Date(Date.now() - STATS_HOURS * 60 * 60 * 1000).toISOString();

        forkJoin({
          cameras: camerasApi.list(),
          locations: locationsApi.list(),
          pipelines: pipelinesApi.list(),
          events: eventsApi.list({ start_date: since, limit: 100 }),
        }).subscribe({
          next: ({ cameras, locations, pipelines, events }) => {
            const alerts = events.items
              .map((e) => mapAlert(e, cameras))
              .slice(0, MAX_ALERTS);
            patchState(store, {
              cameras,
              locations,
              pipelines,
              alerts,
              loading: false,
            });
          },
          error: () => patchState(store, { loading: false }),
        });

        refreshStats();
        if (statsTimer) clearInterval(statsTimer);
        statsTimer = setInterval(refreshStats, STATS_REFRESH_MS);

        eventsSub?.unsubscribe();
        eventsSub = ws.connectEvents().subscribe((raw) => {
          if (
            typeof raw['event_type'] === 'string' &&
            String(raw['event_type']).startsWith('PIPELINE_')
          ) {
            return;
          }
          const alert = mapAlert(raw, store.cameras());
          patchState(store, (s) => ({
            alerts: [alert, ...s.alerts].slice(0, MAX_ALERTS),
            pendingEvents: s.pendingEvents + 1,
          }));
          if (alert.severity === 'critical' && store.mode() === 'normal') {
            activateIncident(alert);
          }
        });

        statusSub?.unsubscribe();
        statusSub = ws.connectPipelineStatus().subscribe((msg) => {
          const pid = String(msg['pipeline_id'] ?? '');
          const status = String(msg['status'] ?? '');
          if (!pid || !status) return;
          patchState(store, (s) => ({
            pipelines: s.pipelines.map((p) =>
              p.id === pid ? { ...p, status } : p,
            ),
          }));
        });

        if (clockTimer) clearInterval(clockTimer);
        const tick = () =>
          patchState(store, {
            clock: new Date().toLocaleTimeString([], { hour12: false }),
          });
        tick();
        clockTimer = setInterval(tick, 1000);
      },

      destroy(): void {
        eventsSub?.unsubscribe();
        statusSub?.unsubscribe();
        eventsSub = null;
        statusSub = null;
        if (clockTimer) clearInterval(clockTimer);
        if (statsTimer) clearInterval(statsTimer);
        clockTimer = null;
        statsTimer = null;
      },

      setMode(mode: CgMode): void {
        if (mode === 'normal') {
          patchState(store, {
            mode,
            showIncidentPopup: false,
            showFocusOverlay: false,
          });
          return;
        }
        const alert = store.activeIncident() ?? store.alerts()[0] ?? null;
        if (alert) activateIncident(alert);
        else patchState(store, { mode: 'incident' });
      },

      setSeverityFilter(filter: 'all' | 'critical' | 'warning' | 'info'): void {
        patchState(store, { severityFilter: filter });
      },

      toggleLayer(key: keyof CgLayerToggles): void {
        patchState(store, (s) => ({
          layerToggles: { ...s.layerToggles, [key]: !s.layerToggles[key] },
        }));
      },

      selectAlert(alert: CgLiveAlert): void {
        patchState(store, { activeIncident: alert });
        if (alert.lat != null && alert.lng != null) {
          pushFlyTo(alert.lat, alert.lng);
        }
        if (alert.severity === 'critical' || store.mode() === 'incident') {
          activateIncident(alert);
        }
      },

      closeIncidentPopup(): void {
        patchState(store, { showIncidentPopup: false });
      },

      openFocusOverlay(): void {
        patchState(store, { showFocusOverlay: true });
      },

      closeFocusOverlay(): void {
        patchState(store, { showFocusOverlay: false });
      },

      /** Handle or dismiss the active incident via the real events API. */
      resolveIncident(status: 'handled' | 'dismissed'): void {
        const incident = store.activeIncident();
        if (!incident || store.handlingIncident()) return;
        patchState(store, { handlingIncident: true });
        eventsApi.handle(incident.id, { status }).subscribe({
          next: () => {
            patchState(store, (s) => ({
              handlingIncident: false,
              showIncidentPopup: false,
              showFocusOverlay: false,
              mode: 'normal' as CgMode,
              activeIncident: null,
              pendingEvents: Math.max(0, s.pendingEvents - 1),
              alerts: s.alerts.map((a) =>
                a.id === incident.id ? { ...a, status } : a,
              ),
            }));
            refreshStats();
          },
          error: () => patchState(store, { handlingIncident: false }),
        });
      },

      startPlacing(cameraId: string): void {
        patchState(store, { placingCameraId: cameraId });
      },

      cancelPlacing(): void {
        patchState(store, { placingCameraId: null });
      },

      placeCameraAt(lat: number, lng: number): void {
        const id = store.placingCameraId();
        if (!id) return;
        camerasApi.update(id, { latitude: lat, longitude: lng }).subscribe({
          next: (updated) => {
            patchState(store, (s) => ({
              cameras: s.cameras.map((c) => (c.id === id ? updated : c)),
              placingCameraId: null,
            }));
            pushFlyTo(lat, lng, 16);
          },
        });
      },

      clearFlyTo(): void {
        patchState(store, { flyTo: null });
      },
    };
  }),
);
