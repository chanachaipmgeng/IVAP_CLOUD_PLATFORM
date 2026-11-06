import { CameraResponse, PipelineResponse } from '@app/core/models';
import { resolveApiMediaUrl } from '@app/core/utils/api-media-url';
import {
  pipelineFpsLabel,
  pipelineHasSchedule,
  pipelineRoiKind,
  PipelineRoiKind,
} from './pipeline-config-ui';

export type PipelineTriFilter = 'all' | 'yes' | 'no';

export function pipelinePrimaryLabel(row: PipelineResponse): string {
  if (row.display_name?.trim()) return row.display_name.trim();
  if (row.name?.trim()) return row.name.trim();
  if (row.camera_name && row.model_name) {
    return `${row.camera_name} → ${row.model_name}`;
  }
  if (row.camera_name) return row.camera_name;
  if (row.model_name) return row.model_name;
  return row.id;
}

export function truncateStreamUrl(url: string | null | undefined, max = 44): string {
  if (!url) return '—';
  const t = url.trim();
  if (t.length <= max) return t;
  return `${t.slice(0, max)}\u2026`;
}

export function rowRoiKind(row: PipelineResponse): PipelineRoiKind {
  return pipelineRoiKind(row.ai_config);
}

export function rowHasSchedule(row: PipelineResponse): boolean {
  return pipelineHasSchedule(row.ai_config);
}

export function rowFpsLabel(row: PipelineResponse): string | null {
  return pipelineFpsLabel(row.ai_config);
}

export function canPingCameraProtocol(cam: CameraResponse | null): boolean {
  if (!cam) return false;
  const p = (cam.protocol ?? '').toLowerCase();
  return p !== 'browser' && p !== 'file';
}

export function resolveCameraPreviewUrl(
  cameraPreviewById: Record<string, string | null>,
  cameraId: string | null | undefined,
): string | null {
  if (!cameraId) return null;
  return resolveApiMediaUrl(cameraPreviewById[cameraId] ?? null);
}

export function triFilterToParam(value: PipelineTriFilter): boolean | undefined {
  if (value === 'yes') return true;
  if (value === 'no') return false;
  return undefined;
}

export function resolveInitialPipelineViewMode(): 'table' | 'grid' {
  const saved = localStorage.getItem('pipeline_view_mode');
  if (saved === 'table' || saved === 'grid') return saved;
  if (typeof window !== 'undefined' && window.matchMedia('(max-width: 639px)').matches) {
    return 'grid';
  }
  return 'table';
}
