/** Shared types for the Command Center map UI — real IVAP data only. */

import { EventResponse } from '@app/core/models/event.model';

export type CgMode = 'normal' | 'incident';
export type AlertSeverity = 'critical' | 'warning' | 'info';
/** Map area view: geo map (Leaflet) or indoor floor plan per location. */
export type CgMapView = 'geo' | 'plan';

/** Camera card for the live grid — geo coordinates optional. */
export interface CgCameraCard {
  id: string;
  name: string;
  lat: number | null;
  lng: number | null;
  online: boolean;
  previewUrl: string | null;
  pipelineId: string | null;
  pipelineStatus: string | null;
  /** Events in the last 24h (from /events/stats/by-camera). */
  eventCount: number;
  pendingCount: number;
}

export interface CgMapCamera extends CgCameraCard {
  lat: number;
  lng: number;
}

export interface CgMapLocation {
  id: string;
  name: string;
  lat: number;
  lng: number;
  address: string | null;
}

export interface CgLiveAlert {
  id: string;
  severity: AlertSeverity;
  title: string;
  desc: string;
  time: string;
  eventType: string;
  cameraId: string | null;
  pipelineId: string | null;
  lat: number | null;
  lng: number | null;
  snapshotUrl: string | null;
  clipUrl: string | null;
  status: string;
  /** Full event row — opens the shared event detail dialog. */
  raw: EventResponse | null;
}

export interface CgRiskZone {
  lat: number;
  lng: number;
  radius: number;
  color: string;
  level: 'critical' | 'warning' | 'moderate' | 'safe';
  label?: string;
}

export interface CgLayerToggles {
  heatmap: boolean;
  cameras: boolean;
  locations: boolean;
}

export interface CgHealth {
  camerasTotal: number;
  camerasOnline: number;
  camerasOffline: number;
  pipelinesRunning: number;
  pipelinesError: number;
  pendingEvents: number;
}

export function severityFromEvent(severity?: string | null, eventType?: string): AlertSeverity {
  const s = (severity ?? '').toLowerCase();
  if (s === 'critical' || s === 'error') return 'critical';
  if (s === 'warning' || s === 'warn') return 'warning';
  const t = (eventType ?? '').toLowerCase();
  if (t.includes('fire') || t.includes('violence') || t.includes('accident')) return 'critical';
  if (t.includes('suspicious') || t.includes('intrusion') || t.includes('flood')) return 'warning';
  return 'info';
}

export function riskColor(level: CgRiskZone['level']): string {
  switch (level) {
    case 'critical':
      return '#ef4444';
    case 'warning':
      return '#f59e0b';
    case 'moderate':
      return '#06b6d4';
    default:
      return '#10b981';
  }
}
