import {
  Component,
  DestroyRef,
  OnInit,
  inject,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslateModule } from '@ngx-translate/core';

import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { CameraResponse, LocationResponse, PipelineResponse } from '@app/core/models';
import { AuthService } from '@app/core/services/auth.service';
import { resolveApiMediaUrl } from '@app/core/utils/api-media-url';
import { CameraPreviewDialogComponent } from '@app/shared/components/camera-preview-dialog/camera-preview-dialog.component';
import { EventDetailDialogComponent } from '@app/shared/components/event-detail/event-detail-dialog.component';
import { WallSlotPlayerComponent } from '@app/shared/components/wall-slot-player/wall-slot-player.component';
import { CgMapComponent } from './components/cg-map/cg-map.component';
import { CgCameraCard, CgLiveAlert, CgMode } from './models/command-center.models';
import { CommandCenterStore } from './stores/command-center.store';

@Component({
  selector: 'app-command-center',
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
  templateUrl: './command-center.component.html',
  styleUrl: './command-center.component.scss',
  host: { class: 'ivap-section-page ivap-section-page--stream block' },
})
export class CommandCenterComponent implements OnInit {
  readonly store = inject(CommandCenterStore);
  private readonly destroyRef = inject(DestroyRef);
  private readonly auth = inject(AuthService);
  private readonly dialog = inject(MatDialog);
  private readonly router = inject(Router);

  readonly modes: { id: CgMode; labelKey: string; subKey: string; icon: string }[] = [
    {
      id: 'normal',
      labelKey: 'COMMAND_CENTER.MODE_NORMAL',
      subKey: 'COMMAND_CENTER.MODE_NORMAL_SUB',
      icon: 'visibility',
    },
    {
      id: 'incident',
      labelKey: 'COMMAND_CENTER.MODE_INCIDENT',
      subKey: 'COMMAND_CENTER.MODE_INCIDENT_SUB',
      icon: 'bolt',
    },
  ];

  readonly severityFilters: { id: 'all' | 'critical' | 'warning' | 'info'; labelKey: string }[] = [
    { id: 'all', labelKey: 'COMMAND_CENTER.FILTER_ALL' },
    { id: 'critical', labelKey: 'COMMAND_CENTER.RISK_CRITICAL' },
    { id: 'warning', labelKey: 'COMMAND_CENTER.RISK_WARNING' },
    { id: 'info', labelKey: 'COMMAND_CENTER.FILTER_INFO' },
  ];

  operatorName = 'Operator';

  ngOnInit(): void {
    this.auth.getMe().subscribe({
      next: (u) => {
        this.operatorName = u.full_name || u.email || 'Operator';
      },
    });
    this.store.init();
    this.destroyRef.onDestroy(() => this.store.destroy());
  }

  setMode(mode: CgMode): void {
    this.store.setMode(mode);
  }

  mediaUrl(url: string | null | undefined): string | null {
    return resolveApiMediaUrl(url);
  }

  severityIcon(severity: CgLiveAlert['severity']): string {
    if (severity === 'critical') return 'error';
    if (severity === 'warning') return 'warning';
    return 'info';
  }

  /**
   * Sidebar thumbs: prefer running cameras, fill with still previews up to 8.
   * Live WebSocket players are limited separately via {@link livePlayerPipelineIds}.
   */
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

  /** Pipeline IDs allowed a live player in the sidebar (max 4 running). */
  livePlayerPipelineIds(): Set<string> {
    return new Set(
      this.liveThumbCameras()
        .filter((c) => c.pipelineStatus === 'running' && !!c.pipelineId)
        .slice(0, 4)
        .map((c) => c.pipelineId as string),
    );
  }

  pipelineById(id: string | null | undefined): PipelineResponse | undefined {
    if (!id) return undefined;
    return this.store.pipelines().find((p) => p.id === id);
  }

  footerModeKey(): string {
    return this.store.mode() === 'incident'
      ? 'COMMAND_CENTER.FOOTER_INCIDENT'
      : 'COMMAND_CENTER.FOOTER_NORMAL';
  }

  /** เปิด dialog รายละเอียดเหตุการณ์ (แทนหน้า Live overview เดิม) */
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

  /** จุดกล้องบนแผนผัง: มีไปป์ไลน์รันอยู่ → เปิดดูสด, ไม่มีก็เปิดพรีวิวกล้อง */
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
}
