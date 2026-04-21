import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatDialog } from '@angular/material/dialog';
import { forkJoin } from 'rxjs';
import { APP_DIALOG_DEFAULTS } from '../../core/dialog/app-dialog-defaults';
import { CameraPreviewDialogComponent } from '../cameras/camera-preview-dialog.component';
import { CameraResponse, LocationResponse, PipelineResponse } from '../../core/models';
import { LocationService } from '../../core/services/location.service';
import { CameraService } from '../../core/services/camera.service';
import { AuthService } from '../../core/services/auth.service';
import { PipelineService } from '../../core/services/pipeline.service';
import { WebSocketService } from '../../core/services/websocket.service';
import { environment } from '../../../environments/environment';

@Component({
  selector: 'app-emap-location',
  standalone: true,
  imports: [MatButtonModule, MatIconModule, RouterLink],
  template: `
    <div class="space-y-4">
      <div class="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 class="text-2xl font-bold" style="color: var(--text-primary);">E-Map</h1>
          <p class="text-sm mt-1" style="color: var(--text-muted);">{{ location()?.name }}</p>
        </div>
        <a mat-stroked-button routerLink="/app/locations" class="!rounded-lg">
          <mat-icon class="!text-lg">arrow_back</mat-icon>
          Locations
        </a>
      </div>

      @if (!location()?.map_image_url) {
        <div class="rounded-xl p-6 cyber-border text-sm" style="color: var(--text-muted);">
          No floor plan for this location. Upload via
          <code class="font-mono text-xs">POST /locations/.../floor-plan</code> (multipart image), then set camera map
          positions (0–100%) in camera settings.
        </div>
      } @else {
        <div
          class="relative rounded-xl overflow-hidden cyber-border mx-auto"
          style="max-width: 960px; aspect-ratio: 16/10; background: #111;"
        >
          <img [src]="planUrl()" alt="Floor plan" class="absolute inset-0 w-full h-full object-contain" />
          @for (cam of camerasWithPos(); track cam.id) {
            <button
              type="button"
              class="absolute z-10 w-5 h-5 -ml-2.5 -mt-2.5 rounded-full border-2 border-white shadow-lg cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400/80 hover:scale-110 transition-transform"
              [class.animate-pulse]="highlightedCameraId() === cam.id"
              [style.left.%]="cam.map_pos_x!"
              [style.top.%]="cam.map_pos_y!"
              [style.background]="highlightedCameraId() === cam.id ? 'var(--accent-red)' : 'var(--accent-cyan)'"
              [attr.title]="cam.name"
              [attr.aria-label]="'Open preview: ' + cam.name"
              (click)="openCameraPreview(cam); $event.stopPropagation()"
            ></button>
          }
        </div>
      }
    </div>
  `,
})
export class EmapLocationComponent implements OnInit {
  route = inject(ActivatedRoute);
  private locationService = inject(LocationService);
  private cameraService = inject(CameraService);
  private pipelineService = inject(PipelineService);
  private authService = inject(AuthService);
  private wsService = inject(WebSocketService);
  private destroyRef = inject(DestroyRef);
  private dialog = inject(MatDialog);

  location = signal<LocationResponse | null>(null);
  camerasWithPos = signal<CameraResponse[]>([]);
  highlightedCameraId = signal<string | null>(null);
  private pipelineToCamera = new Map<string, string>();

  planUrl(): string {
    const u = this.location()?.map_image_url;
    if (!u) return '';
    if (u.startsWith('http')) return u;
    return `${environment.staticUrl}${u}`;
  }

  ngOnInit(): void {
    const lid = this.route.snapshot.paramMap.get('locationId')!;
    forkJoin({ me: this.authService.getMe() }).subscribe({
      next: ({ me }) => {
        const cid = me.company_id ?? undefined;
        this.locationService.getById(lid, cid).subscribe({
          next: (loc) => {
            this.location.set(loc);
            this.cameraService.list(cid).subscribe({
              next: (cams) => {
                const at = cams.filter(
                  (c) => c.location_id === lid && c.map_pos_x != null && c.map_pos_y != null,
                );
                this.camerasWithPos.set(at);
                this.pipelineService.list(cid).subscribe({
                  next: (pipes) => {
                    const list = Array.isArray(pipes) ? pipes : [];
                    this.pipelineToCamera.clear();
                    for (const p of list as PipelineResponse[]) {
                      this.pipelineToCamera.set(p.id, p.camera_id);
                    }
                  },
                });
              },
            });
          },
        });
      },
    });

    this.wsService
      .connectEvents()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (ev: Record<string, unknown>) => {
          const pid = ev['pipeline_id'] as string | undefined;
          if (!pid) return;
          const camId = this.pipelineToCamera.get(pid);
          if (!camId) return;
          const locCams = new Set(this.camerasWithPos().map((c) => c.id));
          if (!locCams.has(camId)) return;
          this.highlightedCameraId.set(camId);
          setTimeout(() => this.highlightedCameraId.set(null), 4000);
        },
      });
  }

  openCameraPreview(cam: CameraResponse): void {
    this.dialog.open(CameraPreviewDialogComponent, {
      ...APP_DIALOG_DEFAULTS,
      data: cam,
    });
  }
}
