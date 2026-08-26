import { Component, inject } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslateModule } from '@ngx-translate/core';

import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { CameraResponse, LocationResponse, PipelineResponse } from '@app/core/models';
import { MAX_CONCURRENT_LIVE_PLAYERS } from '@app/core/constants/live-player-limits';
import { resolveApiMediaUrl } from '@app/core/utils/api-media-url';
import { CameraPreviewDialogComponent } from '@app/shared/components/camera-preview-dialog/camera-preview-dialog.component';
import { EventDetailDialogComponent } from '@app/shared/components/event-detail/event-detail-dialog.component';
import { WallSlotPlayerComponent } from '@app/shared/components/wall-slot-player/wall-slot-player.component';
import { CgMapComponent } from './components/cg-map/cg-map.component';
import { CgCameraCard, CgLiveAlert } from './models/command-center.models';
import { CommandCenterStore } from './stores/command-center.store';

@Component({
  selector: 'app-command-center-map',
  standalone: true,
  imports: [
    TranslateModule,
    MatIconModule,
    MatButtonModule,
    MatTooltipModule,
    RouterLink,
    CgMapComponent,
    WallSlotPlayerComponent,
  ],
  templateUrl: './command-center-map.component.html',
  styleUrl: './command-center.component.scss',
  host: { class: 'block min-h-0 flex-1' },
})
export class CommandCenterMapComponent {
  readonly store = inject(CommandCenterStore);
  private readonly dialog = inject(MatDialog);
  private readonly router = inject(Router);

  readonly severityFilters: { id: 'all' | 'critical' | 'warning' | 'info'; labelKey: string }[] = [
    { id: 'all', labelKey: 'COMMAND_CENTER.FILTER_ALL' },
    { id: 'critical', labelKey: 'COMMAND_CENTER.RISK_CRITICAL' },
    { id: 'warning', labelKey: 'COMMAND_CENTER.RISK_WARNING' },
    { id: 'info', labelKey: 'COMMAND_CENTER.FILTER_INFO' },
  ];

  mediaUrl(url: string | null | undefined): string | null {
    return resolveApiMediaUrl(url);
  }

  severityIcon(severity: CgLiveAlert['severity']): string {
    if (severity === 'critical') return 'error';
    if (severity === 'warning') return 'warning';
    return 'info';
  }

  /** Sidebar thumbs: prefer running cameras, fill with still previews up to 8. */
  liveThumbCameras(): CgCameraCard[] {
    const focusPid =
      this.store.showFocusOverlay() ? this.store.incidentPipelineId() : null;
    const cams = this.store
      .cameraCards()
      .filter((c) => c.pipelineId !== focusPid);
    const running = cams.filter((c) => c.pipelineStatus === 'running');
    const rest = cams.filter((c) => c.pipelineStatus !== 'running');
    return [...running, ...rest].slice(0, 8);
  }

  /** Pipeline IDs allowed a live player in the sidebar (max shared live cap). */
  livePlayerPipelineIds(): Set<string> {
    return new Set(
      this.liveThumbCameras()
        .filter((c) => c.pipelineStatus === 'running' && !!c.pipelineId)
        .slice(0, MAX_CONCURRENT_LIVE_PLAYERS)
        .map((c) => c.pipelineId as string),
    );
  }

  pipelineById(id: string | null | undefined): PipelineResponse | undefined {
    if (!id) return undefined;
    return this.store.pipelines().find((p) => p.id === id);
  }

  openAlertDetail(alert: CgLiveAlert, ev: Event): void {
    ev.stopPropagation();
    if (!alert.raw) return;
    this.dialog.open(EventDetailDialogComponent, {
      ...APP_M3_DIALOG_DEFAULTS,
      data: alert.raw,
    });
  }

  planImageUrl(loc: LocationResponse): string | null {
    return resolveApiMediaUrl(loc.map_image_url);
  }

  openPlanCamera(cam: CameraResponse): void {
    const running = this.store
      .pipelines()
      .find((p) => p.camera_id === cam.id && p.status === 'running');
    if (running) {
      void this.router.navigate(['/app', 'live', running.id]);
      return;
    }
    this.dialog.open(CameraPreviewDialogComponent, {
      ...APP_M3_DIALOG_DEFAULTS,
      data: cam,
    });
  }

  planCameraOnline(cam: CameraResponse): boolean {
    return this.store
      .pipelines()
      .some((p) => p.camera_id === cam.id && p.status === 'running');
  }

  /** Deep-link to Playback with camera + event time window. */
  playbackQueryParams(inc: CgLiveAlert): Record<string, string> {
    const params: Record<string, string> = {};
    if (inc.cameraId) params['camera_id'] = inc.cameraId;
    if (inc.raw?.created_at) {
      const d = new Date(inc.raw.created_at);
      if (!Number.isNaN(d.getTime())) {
        params['start_date'] = d.toISOString();
      }
    }
    return params;
  }
}
