import {
  Component,
  DestroyRef,
  ElementRef,
  HostListener,
  inject,
  OnInit,
  signal,
  ViewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatDialog } from '@angular/material/dialog';
import { CdkDragDrop, DragDropModule } from '@angular/cdk/drag-drop';
import { forkJoin } from 'rxjs';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { APP_M3_DIALOG_DEFAULTS } from '../../core/dialog/app-dialog-defaults';
import { CameraPreviewDialogComponent } from '../cameras/camera-preview-dialog.component';
import {
  CameraResponse,
  LocationResponse,
  PipelineResponse,
  UserResponse,
} from '../../core/models';
import { LocationService } from '../../core/services/location.service';
import { CameraService } from '../../core/services/camera.service';
import { AuthService } from '../../core/services/auth.service';
import { PipelineService } from '../../core/services/pipeline.service';
import { WebSocketService } from '../../core/services/websocket.service';
import { TokenService } from '../../core/services/token.service';
import { environment } from '../../../environments/environment';

@Component({
  selector: 'app-emap-location',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [MatButtonModule, MatIconModule, RouterLink, DragDropModule, TranslateModule],
  template: `
    <div class="space-y-4 h-full flex flex-col min-h-0">
      <header class="page-header">
        <div class="page-header-title min-w-0">
          <h1 class="page-title m-0">{{ 'EMAP.TITLE' | translate }}</h1>
          <p class="page-subtitle">{{ location()?.name }}</p>
          @if (canDragMarkers()) {
            <p class="text-xs mt-1" style="color: var(--accent-cyan);">
              {{ 'EMAP.DRAG_HINT' | translate }}
            </p>
          }
        </div>
        <div class="page-header-actions">
          <a mat-stroked-button routerLink="/app/locations" class="!rounded-lg">
            <mat-icon class="!text-lg">arrow_back</mat-icon>
            {{ 'EMAP.BACK_LOCATIONS' | translate }}
          </a>
        </div>
      </header>

      <div class="flex-1 flex gap-4 min-h-0 relative">
        <!-- Main E-Map Canvas -->
        <div class="flex-1 min-w-0 rounded-xl overflow-hidden ivap-panel ivap-media-stage relative">
          @if (!location()?.map_image_url) {
            <div class="p-6 text-center mt-10 flex flex-col items-center gap-3">
              <p class="text-sm text-muted">{{ 'EMAP.NO_FLOOR_PLAN' | translate }}</p>
              @if (canDragMarkers()) {
                <button mat-stroked-button type="button" (click)="floorPlanInput.click()" [disabled]="uploadingPlan()">
                  <mat-icon>upload_file</mat-icon>
                  {{ 'EMAP.UPLOAD_FLOOR_PLAN' | translate }}
                </button>
                <input #floorPlanInput type="file" accept="image/*" class="hidden" (change)="uploadFloorPlan($event)" />
              }
            </div>
          } @else {
            <div
              #floorPlanHost
              class="w-full h-full relative select-none touch-none overflow-hidden"
              cdkDropList
              (cdkDropListDropped)="onDropCamera($event)"
            >
              <img [src]="planUrl()" [attr.alt]="'EMAP.FLOOR_PLAN_ALT' | translate" class="absolute inset-0 w-full h-full object-contain pointer-events-none" />
              @for (cam of camerasWithPos(); track cam.id) {
                <button
                  type="button"
                  class="absolute z-10 w-5 h-5 -ml-2.5 -mt-2.5 rounded-full border-2 border-white shadow-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400/80 transition-transform"
                  [class.cursor-grab]="canDragMarkers()"
                  [class.cursor-pointer]="!canDragMarkers()"
                  [class.scale-110]="dragCameraId() === cam.id"
                  [class.animate-pulse]="highlightedCameraId() === cam.id && dragCameraId() !== cam.id"
                  [style.left.%]="cam.map_pos_x!"
                  [style.top.%]="cam.map_pos_y!"
                  [style.background]="highlightedCameraId() === cam.id ? 'var(--accent-red)' : 'var(--accent-cyan)'"
                  [attr.title]="cam.name"
                  [attr.aria-label]="'EMAP.MARKER_ARIA' | translate: { name: cam.name }"
                  (click)="onMarkerClick($event, cam)"
                  (pointerdown)="onMarkerPointerDown($event, cam)"
                ></button>
              }
            </div>
          }
        </div>

        <!-- Sidebar for unassigned cameras -->
        @if (canDragMarkers()) {
          <div class="w-64 shrink-0 rounded-xl ivap-panel flex flex-col min-h-0 overflow-hidden">
            <div class="p-3 border-b border-[var(--glass-border)] shrink-0">
              <h3 class="text-sm font-semibold m-0 text-secondary">{{ 'EMAP.UNASSIGNED_TITLE' | translate }}</h3>
              <p class="text-xs mt-1 text-muted">{{ 'EMAP.UNASSIGNED_HINT' | translate }}</p>
            </div>
            <div class="flex-1 overflow-y-auto p-2 space-y-2">
              @for (cam of unassignedCameras(); track cam.id) {
                <div
                  cdkDrag
                  [cdkDragData]="cam"
                  class="p-3 rounded-lg glass-inset-row ivap-media-stage cursor-grab active:cursor-grabbing text-sm flex items-center gap-2 hover:opacity-90"
                >
                  <mat-icon class="!text-lg text-muted">videocam</mat-icon>
                  <span class="truncate text-primary">{{ cam.name }}</span>
                  <div *cdkDragPreview class="p-3 rounded-lg glass-inset-row text-sm shadow-xl flex items-center gap-2 text-primary" style="width: 200px;">
                    <mat-icon class="!text-lg" style="color: var(--accent-cyan);">videocam</mat-icon>
                    <span class="truncate">{{ cam.name }}</span>
                  </div>
                </div>
              }
              @if (unassignedCameras().length === 0) {
                <div class="text-center p-4 text-xs text-muted">
                  {{ 'EMAP.UNASSIGNED_EMPTY' | translate }}
                </div>
              }
            </div>
          </div>
        }
      </div>
    </div>
  `,
})
export class EmapLocationComponent implements OnInit {
  @ViewChild('floorPlanHost') floorPlanHost?: ElementRef<HTMLElement>;

  route = inject(ActivatedRoute);
  private locationService = inject(LocationService);
  private cameraService = inject(CameraService);
  private pipelineService = inject(PipelineService);
  private authService = inject(AuthService);
  private wsService = inject(WebSocketService);
  private destroyRef = inject(DestroyRef);
  private dialog = inject(MatDialog);
  private tokenService = inject(TokenService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  location = signal<LocationResponse | null>(null);
  camerasWithPos = signal<CameraResponse[]>([]);
  unassignedCameras = signal<CameraResponse[]>([]);
  highlightedCameraId = signal<string | null>(null);
  canDragMarkers = signal(false);
  dragCameraId = signal<string | null>(null);
  uploadingPlan = signal(false);

  private pipelineToCamera = new Map<string, string>();
  private dragPointerId: number | null = null;
  private dragTargetEl: HTMLElement | null = null;
  private dragStartClientX = 0;
  private dragStartClientY = 0;
  private dragMoved = false;
  private suppressNextMarkerClick = false;

  planUrl(): string {
    const u = this.location()?.map_image_url;
    if (!u) return '';
    if (u.startsWith('http')) return u;
    return `${environment.staticUrl}${u}`;
  }

  ngOnInit(): void {
    const lid = this.route.snapshot.paramMap.get('locationId')!;
    forkJoin({ me: this.authService.getMe() }).subscribe({
      next: ({ me }: { me: UserResponse }) => {
        this.canDragMarkers.set(me.role === 'company_admin' || me.role === 'superadmin');
        const cid = me.company_id ?? undefined;
        this.locationService.getById(lid, cid).subscribe({
          next: (loc: LocationResponse) => {
            this.location.set(loc);
            this.cameraService.list(cid).subscribe({
              next: (cams: CameraResponse[]) => {
                const at = cams.filter(
                  (c: CameraResponse) =>
                    c.location_id === lid && c.map_pos_x != null && c.map_pos_y != null,
                );
                const unassigned = cams.filter(
                  (c: CameraResponse) =>
                    !c.location_id || (c.location_id === lid && (c.map_pos_x == null || c.map_pos_y == null))
                );
                this.camerasWithPos.set(at);
                this.unassignedCameras.set(unassigned);
                this.pipelineService.list(cid).subscribe({
                  next: (pipes: PipelineResponse[]) => {
                    const list = Array.isArray(pipes) ? pipes : [];
                    this.pipelineToCamera.clear();
                    for (const p of list) {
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
          const locCams = new Set(this.camerasWithPos().map((c: CameraResponse) => c.id));
          if (!locCams.has(camId)) return;
          this.highlightedCameraId.set(camId);
          setTimeout(() => this.highlightedCameraId.set(null), 4000);
        },
      });
  }

  onMarkerClick(ev: MouseEvent, cam: CameraResponse): void {
    if (this.suppressNextMarkerClick) {
      this.suppressNextMarkerClick = false;
      ev.preventDefault();
      return;
    }
    this.openCameraPreview(cam);
  }

  onMarkerPointerDown(ev: PointerEvent, cam: CameraResponse): void {
    if (!this.canDragMarkers()) return;
    ev.preventDefault();
    ev.stopPropagation();
    this.dragPointerId = ev.pointerId;
    this.dragCameraId.set(cam.id);
    this.dragStartClientX = ev.clientX;
    this.dragStartClientY = ev.clientY;
    this.dragMoved = false;
    this.dragTargetEl = ev.currentTarget as HTMLElement;
    this.dragTargetEl.setPointerCapture(ev.pointerId);
  }

  @HostListener('document:pointermove', ['$event'])
  onDocumentPointerMove(ev: PointerEvent): void {
    if (this.dragPointerId == null || ev.pointerId !== this.dragPointerId) return;
    const dx = ev.clientX - this.dragStartClientX;
    const dy = ev.clientY - this.dragStartClientY;
    if (Math.hypot(dx, dy) > 4) this.dragMoved = true;

    const host = this.floorPlanHost?.nativeElement;
    const camId = this.dragCameraId();
    if (!host || !camId) return;

    const r = host.getBoundingClientRect();
    const x = ((ev.clientX - r.left) / r.width) * 100;
    const y = ((ev.clientY - r.top) / r.height) * 100;
    const nx = Math.round(Math.max(0, Math.min(100, x)) * 100) / 100;
    const ny = Math.round(Math.max(0, Math.min(100, y)) * 100) / 100;

    this.camerasWithPos.update((list: CameraResponse[]) =>
      list.map((c: CameraResponse) =>
        c.id === camId ? { ...c, map_pos_x: nx, map_pos_y: ny } : c,
      ),
    );
  }

  @HostListener('document:pointerup', ['$event'])
  onDocumentPointerUp(ev: PointerEvent): void {
    if (this.dragPointerId == null || ev.pointerId !== this.dragPointerId) return;
    const camId = this.dragCameraId();
    this.dragPointerId = null;
    this.dragCameraId.set(null);
    if (!camId) return;

    if (this.dragTargetEl) {
      try {
        this.dragTargetEl.releasePointerCapture(ev.pointerId);
      } catch {
        /* ignore */
      }
      this.dragTargetEl = null;
    }

    if (this.dragMoved) {
      this.suppressNextMarkerClick = true;
      const cam = this.camerasWithPos().find((c: CameraResponse) => c.id === camId);
      if (!cam || cam.map_pos_x == null || cam.map_pos_y == null) return;
      const companyId = this.tokenService.getCompanyId() ?? undefined;
      this.cameraService
        .update(camId, { map_pos_x: cam.map_pos_x, map_pos_y: cam.map_pos_y, location_id: this.location()?.id }, companyId)
        .subscribe({
          next: () =>
            this.toastr.success(
              this.translate.instant('EMAP.POSITION_SAVED'),
              this.translate.instant('TOAST.SUCCESS'),
              { timeOut: 2000 },
            ),
          error: () =>
            this.toastr.error(
              this.translate.instant('EMAP.POSITION_SAVE_FAIL'),
              this.translate.instant('TOAST.ERROR'),
            ),
        });
    }
  }

  onDropCamera(event: CdkDragDrop<CameraResponse[]>): void {
    if (!this.canDragMarkers()) return;
    const host = this.floorPlanHost?.nativeElement;
    const cam = event.item.data as CameraResponse;
    if (!host || !cam) return;

    // Get drop position relative to the floor plan host
    const r = host.getBoundingClientRect();
    const x = ((event.dropPoint.x - r.left) / r.width) * 100;
    const y = ((event.dropPoint.y - r.top) / r.height) * 100;
    const nx = Math.round(Math.max(0, Math.min(100, x)) * 100) / 100;
    const ny = Math.round(Math.max(0, Math.min(100, y)) * 100) / 100;

    const companyId = this.tokenService.getCompanyId() ?? undefined;
    const locId = this.location()?.id;
    if (!locId) return;

    this.cameraService.update(cam.id, { location_id: locId, map_pos_x: nx, map_pos_y: ny }, companyId).subscribe({
      next: (updatedCam: CameraResponse) => {
        this.toastr.success(
          this.translate.instant('EMAP.PLACED_SUCCESS'),
          this.translate.instant('TOAST.SUCCESS'),
        );
        // move from unassigned to with pos
        this.unassignedCameras.update((list) => list.filter(c => c.id !== updatedCam.id));
        this.camerasWithPos.update((list) => [...list, updatedCam]);
      },
      error: () =>
        this.toastr.error(
          this.translate.instant('EMAP.PLACE_FAIL'),
          this.translate.instant('TOAST.ERROR'),
        ),
    });
  }

  uploadFloorPlan(event: Event): void {
    const file = (event.target as HTMLInputElement).files?.[0];
    const loc = this.location();
    if (!file || !loc) return;
    this.uploadingPlan.set(true);
    const companyId = this.tokenService.getCompanyId() ?? undefined;
    this.locationService.uploadFloorPlan(loc.id, file, companyId).subscribe({
      next: (updated) => {
        this.location.set(updated);
        this.uploadingPlan.set(false);
        this.toastr.success(this.translate.instant('EMAP.FLOOR_PLAN_UPLOADED'), this.translate.instant('TOAST.SUCCESS'));
      },
      error: (err) => {
        this.uploadingPlan.set(false);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  openCameraPreview(cam: CameraResponse): void {
    this.dialog.open(CameraPreviewDialogComponent, {
      ...APP_M3_DIALOG_DEFAULTS,
      data: cam,
    });
  }
}
