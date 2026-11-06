import { CommonModule } from '@angular/common';
import { BreakpointObserver } from '@angular/cdk/layout';
import {
  AfterViewInit,
  Component,
  DestroyRef,
  ElementRef,
  HostListener,
  ViewChild,
  effect,
  inject,
  input,
  model,
  signal,
} from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { FormGroup, ReactiveFormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatDialog } from '@angular/material/dialog';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { map } from 'rxjs/operators';
import { Subscription, take, timer } from 'rxjs';
import { CameraResponse } from '@app/core/models';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { CameraService } from '@app/core/services/camera.service';
import { WebSocketService } from '@app/core/services/websocket.service';
import { resolveApiMediaUrl } from '@app/core/utils/api-media-url';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { CameraDialogComponent } from '@app/shared/components/camera-dialog/camera-dialog.component';
import {
  ROI_HANDLE_PX,
  ROI_RECT_MIN,
  RoiNormRect,
  RoiRectHandle,
  clampNormRect,
  parseRoiScalar,
  roundNorm,
} from '@app/features/pipelines/pipeline-dialog-form.util';

@Component({
  selector: 'app-pipeline-roi-editor',
  standalone: true,
  imports: [
    CommonModule,
    ReactiveFormsModule,
    MatExpansionModule,
    MatSlideToggleModule,
    MatButtonToggleModule,
    MatButtonModule,
    MatIconModule,
    MatFormFieldModule,
    MatInputModule,
    TranslateModule,
    IvapFormFieldDirective,
  ],
  templateUrl: './pipeline-roi-editor.component.html',
  styleUrl: './pipeline-roi-editor.component.scss',
})
export class PipelineRoiEditorComponent implements AfterViewInit {
  private readonly destroyRef = inject(DestroyRef);
  private readonly cameraService = inject(CameraService);
  private readonly wsService = inject(WebSocketService);
  private readonly dialog = inject(MatDialog);
  private readonly toastr = inject(ToastrService);
  private readonly translate = inject(TranslateService);
  private readonly breakpoints = inject(BreakpointObserver);

  readonly advancedGroup = input.required<FormGroup>();
  readonly cameraId = input<string | null>(null);
  readonly cameras = input.required<CameraResponse[]>();
  readonly initialExpanded = input(false);

  /** Touch screens struggle with precise ROI edits — preview only ≤767px. */
  readonly mobileReadOnly = toSignal(
    this.breakpoints.observe('(max-width: 767.98px)').pipe(map((s) => s.matches)),
    {
      initialValue:
        typeof window !== 'undefined' &&
        window.matchMedia('(max-width: 767.98px)').matches,
    },
  );

  readonly polygonPoints = model<{ x: number; y: number }[]>([]);

  @ViewChild('roiCanvasWrap') roiCanvasWrapRef?: ElementRef<HTMLDivElement>;
  @ViewChild('roiCanvas') roiCanvasRef?: ElementRef<HTMLCanvasElement>;

  roiSnapshotImg: HTMLImageElement | null = null;
  roiSnapshotLoading = signal(false);
  roiSnapshotSource = signal<'saved' | 'live' | 'browser' | null>(null);

  /** Local refresh after camera dialog save (parent `cameras` input is read-only). */
  private camerasRefresh = signal<CameraResponse[] | null>(null);
  private roiPreviewSubscription: Subscription | null = null;
  private roiPreviewSessionId: string | null = null;
  private roiBackdropHintShown = false;
  private roiRectPointerActive = false;
  private roiRectDragMode: 'create' | 'move' | 'resize' | 'polygon-vertex' | null = null;
  private roiRectResizeHandle: RoiRectHandle | null = null;
  private roiRectAnchor = { x: 0, y: 0 };
  private roiRectStart: RoiNormRect = { x: 0, y: 0, w: 0, h: 0 };
  private roiPolygonVertexIndex: number | null = null;
  private roiCanvasPointerMoved = false;
  private roiSuppressNextClick = false;

  constructor() {
    effect(() => {
      this.cameraId();
      this.roiSnapshotImg = null;
      this.roiSnapshotSource.set(null);
      this.tryLoadCameraPreviewSnapshot();
    });

    this.destroyRef.onDestroy(() => {
      this.stopRoiPreview('destroy');
    });
  }

  ngAfterViewInit(): void {
    setTimeout(() => this.redrawRoiCanvas(), 0);
    setTimeout(() => this.redrawRoiCanvas(), 200);

    const adv = this.advancedGroup();
    adv.controls['roi_enabled'].valueChanges
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((on) => {
        setTimeout(() => this.redrawRoiCanvas(), 0);
        if (on) {
          this.tryLoadCameraPreviewSnapshot();
          setTimeout(() => this.maybeHintMissingRoiBackdrop(), 600);
        }
      });
    adv.controls['roi_kind'].valueChanges
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => setTimeout(() => this.redrawRoiCanvas(), 0));
    for (const key of ['roi_x', 'roi_y', 'roi_w', 'roi_h'] as const) {
      adv.controls[key].valueChanges
        .pipe(takeUntilDestroyed(this.destroyRef))
        .subscribe(() => setTimeout(() => this.redrawRoiCanvas(), 0));
    }

    if (adv.controls['roi_enabled'].value) {
      setTimeout(() => this.tryLoadCameraPreviewSnapshot(), 400);
    }
  }

  private effectiveCameras(): CameraResponse[] {
    return this.camerasRefresh() ?? this.cameras();
  }

  /** Load saved camera card snapshot as ROI backdrop when available. */
  tryLoadCameraPreviewSnapshot(): void {
    if (this.roiSnapshotImg) return;
    const camId = this.cameraId();
    if (!camId) return;
    const cam = this.effectiveCameras().find((c) => c.id === camId);
    const url = resolveApiMediaUrl(cam?.preview_image_url);
    if (!url) return;
    const img = new Image();
    img.onload = () => {
      if (this.roiSnapshotImg) return;
      this.roiSnapshotImg = img;
      this.roiSnapshotSource.set('saved');
      this.redrawRoiCanvas();
    };
    img.onerror = () => undefined;
    img.src = url;
  }

  selectedCamera(): CameraResponse | undefined {
    const camId = this.cameraId();
    return camId ? this.effectiveCameras().find((c) => c.id === camId) : undefined;
  }

  isBrowserCamera(): boolean {
    return this.selectedCamera()?.protocol === 'browser';
  }

  selectedCameraHasSnapshot(): boolean {
    return Boolean(this.selectedCamera()?.preview_image_url?.trim());
  }

  openSelectedCameraDialog(): void {
    const cam = this.selectedCamera();
    if (!cam) {
      this.toastr.warning(this.translate.instant('PIPELINES.DIALOG.ROI_NEED_CAMERA'));
      return;
    }
    this.dialog
      .open(CameraDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data: cam })
      .afterClosed()
      .subscribe((saved) => {
        if (!saved) return;
        this.cameraService.list().subscribe({
          next: (cams) => {
            this.camerasRefresh.set(cams);
            this.roiSnapshotImg = null;
            this.roiSnapshotSource.set(null);
            this.tryLoadCameraPreviewSnapshot();
          },
        });
      });
  }

  private maybeHintMissingRoiBackdrop(): void {
    if (this.roiBackdropHintShown) return;
    if (!this.advancedGroup().controls['roi_enabled'].value) return;
    if (this.roiSnapshotImg || this.roiSnapshotLoading()) return;
    if (!this.cameraId()) return;
    this.roiBackdropHintShown = true;
    this.toastr.info(this.translate.instant('PIPELINES.DIALOG.ROI_BACKDROP_MISSING'));
  }

  private normFromCanvasEvent(ev: { clientX: number; clientY: number }): { x: number; y: number } | null {
    const el = this.roiCanvasRef?.nativeElement;
    if (!el) return null;
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return null;
    return {
      x: Math.min(1, Math.max(0, (ev.clientX - r.left) / r.width)),
      y: Math.min(1, Math.max(0, (ev.clientY - r.top) / r.height)),
    };
  }

  private readRoiRectFromForm(): RoiNormRect | null {
    const adv = this.advancedGroup();
    const x = parseRoiScalar(adv.controls['roi_x']);
    const y = parseRoiScalar(adv.controls['roi_y']);
    const w = parseRoiScalar(adv.controls['roi_w']);
    const h = parseRoiScalar(adv.controls['roi_h']);
    if (!Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(w) || !Number.isFinite(h)) {
      return null;
    }
    if (w <= 0 || h <= 0) return null;
    return { x, y, w, h };
  }

  private patchRoiRect(rect: RoiNormRect, emitEvent = true): void {
    const c = clampNormRect(rect);
    this.advancedGroup().patchValue(
      {
        roi_x: roundNorm(c.x),
        roi_y: roundNorm(c.y),
        roi_w: roundNorm(c.w),
        roi_h: roundNorm(c.h),
      },
      { emitEvent },
    );
    this.redrawRoiCanvas();
  }

  private hitTestRoiRectHandle(
    norm: { x: number; y: number },
    rect: RoiNormRect,
    wCss: number,
    hCss: number,
  ): RoiRectHandle | null {
    const px = norm.x * wCss;
    const py = norm.y * hCss;
    const rx = rect.x * wCss;
    const ry = rect.y * hCss;
    const rw = rect.w * wCss;
    const rh = rect.h * hCss;
    const t = ROI_HANDLE_PX;
    const near = (a: number, b: number) => Math.abs(a - b) <= t;
    const inBox = px >= rx && px <= rx + rw && py >= ry && py <= ry + rh;
    if (!inBox) return null;
    const left = near(px, rx);
    const right = near(px, rx + rw);
    const top = near(py, ry);
    const bottom = near(py, ry + rh);
    if (top && left) return 'nw';
    if (top && right) return 'ne';
    if (bottom && left) return 'sw';
    if (bottom && right) return 'se';
    if (top) return 'n';
    if (bottom) return 's';
    if (left) return 'w';
    if (right) return 'e';
    return 'body';
  }

  private applyRectResize(handle: RoiRectHandle, start: RoiNormRect, norm: { x: number; y: number }): RoiNormRect {
    let { x, y, w, h } = start;
    switch (handle) {
      case 'se':
        w = norm.x - x;
        h = norm.y - y;
        break;
      case 'sw':
        w = x + w - norm.x;
        x = norm.x;
        h = norm.y - y;
        break;
      case 'ne':
        w = norm.x - x;
        h = y + h - norm.y;
        y = norm.y;
        break;
      case 'nw':
        w = x + w - norm.x;
        h = y + h - norm.y;
        x = norm.x;
        y = norm.y;
        break;
      case 'n':
        h = y + h - norm.y;
        y = norm.y;
        break;
      case 's':
        h = norm.y - y;
        break;
      case 'e':
        w = norm.x - x;
        break;
      case 'w':
        w = x + w - norm.x;
        x = norm.x;
        break;
      default:
        break;
    }
    return clampNormRect({ x, y, w, h });
  }

  private hitTestPolygonVertex(
    norm: { x: number; y: number },
    pts: { x: number; y: number }[],
    wCss: number,
    hCss: number,
  ): number {
    const t = ROI_HANDLE_PX + 4;
    let best = -1;
    let bestDist = t;
    for (let i = 0; i < pts.length; i++) {
      const px = pts[i].x * wCss;
      const py = pts[i].y * hCss;
      const d = Math.hypot(norm.x * wCss - px, norm.y * hCss - py);
      if (d <= bestDist) {
        bestDist = d;
        best = i;
      }
    }
    return best;
  }

  onRoiCanvasPointerDown(ev: PointerEvent): void {
    if (this.mobileReadOnly()) return;
    if (!this.advancedGroup().controls['roi_enabled'].value) return;
    const kind = this.advancedGroup().controls['roi_kind'].value;
    const norm = this.normFromCanvasEvent(ev);
    if (!norm) return;
    ev.preventDefault();
    const canvas = this.roiCanvasRef?.nativeElement;
    canvas?.setPointerCapture(ev.pointerId);
    this.roiRectPointerActive = true;
    this.roiCanvasPointerMoved = false;

    if (kind === 'polygon') {
      const wrap = this.roiCanvasWrapRef?.nativeElement;
      const pts = this.polygonPoints();
      const idx =
        wrap && pts.length
          ? this.hitTestPolygonVertex(norm, pts, wrap.clientWidth, wrap.clientHeight)
          : -1;
      if (idx >= 0) {
        this.roiRectDragMode = 'polygon-vertex';
        this.roiPolygonVertexIndex = idx;
        this.roiRectAnchor = { ...norm };
      } else {
        this.roiRectPointerActive = false;
        try {
          canvas?.releasePointerCapture(ev.pointerId);
        } catch {
          /* already released */
        }
      }
      return;
    }

    if (kind !== 'rect') return;
    const rect = this.readRoiRectFromForm();
    const wrap = this.roiCanvasWrapRef?.nativeElement;
    const handle =
      rect && wrap
        ? this.hitTestRoiRectHandle(norm, rect, wrap.clientWidth, wrap.clientHeight)
        : null;
    this.roiRectAnchor = { ...norm };
    if (handle && handle !== 'body') {
      this.roiRectDragMode = 'resize';
      this.roiRectResizeHandle = handle;
      this.roiRectStart = { ...rect! };
    } else if (handle === 'body' && rect) {
      this.roiRectDragMode = 'move';
      this.roiRectResizeHandle = null;
      this.roiRectStart = { ...rect };
    } else {
      this.roiRectDragMode = 'create';
      this.roiRectResizeHandle = null;
      this.roiRectStart = { x: norm.x, y: norm.y, w: ROI_RECT_MIN, h: ROI_RECT_MIN };
      this.patchRoiRect(this.roiRectStart, false);
    }
  }

  onRoiCanvasPointerMove(ev: PointerEvent): void {
    if (!this.roiRectPointerActive || !this.roiRectDragMode) return;
    const norm = this.normFromCanvasEvent(ev);
    if (!norm) return;
    ev.preventDefault();
    this.roiCanvasPointerMoved = true;
    if (this.roiRectDragMode === 'polygon-vertex' && this.roiPolygonVertexIndex !== null) {
      const idx = this.roiPolygonVertexIndex;
      const nx = Math.min(1, Math.max(0, norm.x));
      const ny = Math.min(1, Math.max(0, norm.y));
      this.polygonPoints.update((p) =>
        p.map((pt, i) => (i === idx ? { x: nx, y: ny } : pt)),
      );
      this.redrawRoiCanvas();
      return;
    }
    if (this.roiRectDragMode === 'create') {
      const x = Math.min(this.roiRectAnchor.x, norm.x);
      const y = Math.min(this.roiRectAnchor.y, norm.y);
      const w = Math.abs(norm.x - this.roiRectAnchor.x);
      const h = Math.abs(norm.y - this.roiRectAnchor.y);
      this.patchRoiRect({ x, y, w, h }, false);
    } else if (this.roiRectDragMode === 'move') {
      const dx = norm.x - this.roiRectAnchor.x;
      const dy = norm.y - this.roiRectAnchor.y;
      this.patchRoiRect(
        {
          x: this.roiRectStart.x + dx,
          y: this.roiRectStart.y + dy,
          w: this.roiRectStart.w,
          h: this.roiRectStart.h,
        },
        false,
      );
    } else if (this.roiRectDragMode === 'resize' && this.roiRectResizeHandle) {
      this.patchRoiRect(this.applyRectResize(this.roiRectResizeHandle, this.roiRectStart, norm), false);
    }
  }

  onRoiCanvasPointerUp(ev: PointerEvent): void {
    if (!this.roiRectPointerActive) return;
    const canvas = this.roiCanvasRef?.nativeElement;
    try {
      canvas?.releasePointerCapture(ev.pointerId);
    } catch {
      /* already released */
    }
    if (this.roiCanvasPointerMoved) {
      this.roiSuppressNextClick = true;
    }
    this.roiRectPointerActive = false;
    this.roiRectDragMode = null;
    this.roiRectResizeHandle = null;
    this.roiPolygonVertexIndex = null;
    this.advancedGroup().updateValueAndValidity({ emitEvent: true });
  }

  private applyRoiSnapshotImage(img: HTMLImageElement, source: 'live' | 'browser'): void {
    this.roiSnapshotImg = img;
    this.roiSnapshotSource.set(source);
    this.roiSnapshotLoading.set(false);
    this.redrawRoiCanvas();
    this.toastr.success(this.translate.instant('PIPELINES.DIALOG.ROI_FRAME_CAPTURED'));
  }

  async captureBrowserWebcamFrame(): Promise<void> {
    if (!navigator.mediaDevices?.getUserMedia) {
      this.toastr.warning(this.translate.instant('PIPELINES.DIALOG.ROI_BROWSER_UNSUPPORTED'));
      return;
    }
    if (this.roiSnapshotLoading()) return;
    this.roiSnapshotLoading.set(true);
    let stream: MediaStream | null = null;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment', width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      });
      const video = document.createElement('video');
      video.muted = true;
      video.playsInline = true;
      video.srcObject = stream;
      await video.play();
      await new Promise<void>((resolve, reject) => {
        if (video.videoWidth > 0) {
          resolve();
          return;
        }
        video.onloadeddata = () => resolve();
        video.onerror = () => reject(new Error('video'));
        setTimeout(() => reject(new Error('timeout')), 8000);
      });
      const scratch = document.createElement('canvas');
      scratch.width = video.videoWidth;
      scratch.height = video.videoHeight;
      const ctx = scratch.getContext('2d');
      if (!ctx) throw new Error('canvas');
      ctx.drawImage(video, 0, 0);
      const dataUrl = scratch.toDataURL('image/jpeg', 0.88);
      const img = new Image();
      await new Promise<void>((resolve, reject) => {
        img.onload = () => resolve();
        img.onerror = () => reject(new Error('img'));
        img.src = dataUrl;
      });
      this.applyRoiSnapshotImage(img, 'browser');
    } catch {
      this.roiSnapshotLoading.set(false);
      this.toastr.warning(this.translate.instant('PIPELINES.DIALOG.ROI_BROWSER_DENIED'));
    } finally {
      stream?.getTracks().forEach((t) => t.stop());
    }
  }

  @HostListener('window:resize')
  onWindowResize(): void {
    this.redrawRoiCanvas();
  }

  captureCameraFrame(): void {
    const cam = this.selectedCamera();
    if (!cam) {
      this.toastr.warning(this.translate.instant('PIPELINES.DIALOG.ROI_NEED_CAMERA'));
      return;
    }
    if (!cam.stream_url || !cam.protocol) {
      this.toastr.warning(this.translate.instant('PIPELINES.DIALOG.ROI_NEED_STREAM'));
      return;
    }
    if (cam.protocol === 'browser') {
      void this.captureBrowserWebcamFrame();
      return;
    }
    if (this.roiSnapshotLoading()) return;
    this.roiSnapshotLoading.set(true);

    this.cameraService
      .startPreview({ stream_url: cam.stream_url, protocol: cam.protocol })
      .subscribe({
        next: (resp) => {
          const sid = resp.preview_session_id;
          this.roiPreviewSessionId = sid;
          const giveUp = timer(8000).subscribe(() => {
            this.stopRoiPreview('timeout');
            this.toastr.warning(this.translate.instant('PIPELINES.DIALOG.ROI_PREVIEW_FAIL'));
          });
          this.roiPreviewSubscription = this.wsService
            .connectCameraPreview(sid)
            .pipe(take(1))
            .subscribe({
              next: (blob: Blob) => {
                giveUp.unsubscribe();
                const url = URL.createObjectURL(blob);
                const img = new Image();
                img.onload = () => {
                  URL.revokeObjectURL(url);
                  this.applyRoiSnapshotImage(img, 'live');
                };
                img.onerror = () => {
                  this.roiSnapshotLoading.set(false);
                  URL.revokeObjectURL(url);
                  this.toastr.warning(this.translate.instant('PIPELINES.DIALOG.ROI_PREVIEW_FAIL'));
                };
                img.src = url;
                this.stopRoiPreview('captured');
              },
              error: () => {
                giveUp.unsubscribe();
                this.stopRoiPreview('error');
                this.toastr.warning(this.translate.instant('PIPELINES.DIALOG.ROI_PREVIEW_FAIL'));
              },
            });
        },
        error: (err) => {
          this.roiSnapshotLoading.set(false);
          this.toastr.error(
            err?.error?.detail ?? this.translate.instant('PIPELINES.DIALOG.ROI_PREVIEW_FAIL'),
          );
        },
      });
  }

  clearRoiSnapshot(): void {
    this.roiSnapshotImg = null;
    this.roiSnapshotSource.set(null);
    this.redrawRoiCanvas();
  }

  stopRoiPreview(_reason: string): void {
    this.roiSnapshotLoading.set(false);
    const sid = this.roiPreviewSessionId;
    this.roiPreviewSessionId = null;
    if (this.roiPreviewSubscription) {
      this.roiPreviewSubscription.unsubscribe();
      this.roiPreviewSubscription = null;
    }
    if (sid) {
      this.cameraService.stopPreview(sid).subscribe({
        next: () => undefined,
        error: () => undefined,
      });
    }
  }

  onRoiCanvasClick(ev: MouseEvent): void {
    if (this.mobileReadOnly()) return;
    if (this.roiSuppressNextClick) {
      this.roiSuppressNextClick = false;
      return;
    }
    const adv = this.advancedGroup();
    if (!adv.controls['roi_enabled'].value || adv.controls['roi_kind'].value !== 'polygon') {
      return;
    }
    const pts = this.polygonPoints();
    if (pts.length >= 32) {
      this.toastr.warning(
        this.translate.instant('PIPELINES.DIALOG.ROI_POLYGON_MAX'),
        this.translate.instant('PIPELINES.DIALOG.TOAST_TITLE_ERR'),
      );
      return;
    }
    const el = this.roiCanvasRef?.nativeElement;
    if (!el) return;
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return;
    const nx = Math.min(1, Math.max(0, (ev.clientX - r.left) / r.width));
    const ny = Math.min(1, Math.max(0, (ev.clientY - r.top) / r.height));
    this.polygonPoints.update((p) => [...p, { x: nx, y: ny }]);
    this.redrawRoiCanvas();
  }

  undoRoiPolygonPoint(): void {
    this.polygonPoints.update((p) => (p.length ? p.slice(0, -1) : p));
    this.redrawRoiCanvas();
  }

  clearRoiPolygon(): void {
    this.polygonPoints.set([]);
    this.redrawRoiCanvas();
  }

  private themeCssVar(name: string, fallback: string): string {
    if (typeof document === 'undefined') return fallback;
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;
  }

  redrawRoiCanvas(): void {
    const wrap = this.roiCanvasWrapRef?.nativeElement;
    const canvas = this.roiCanvasRef?.nativeElement;
    if (!wrap || !canvas) return;
    const wCss = wrap.clientWidth;
    const hCss = wrap.clientHeight;
    if (wCss <= 1 || hCss <= 1) return;
    const dpr = Math.min(2, typeof window !== 'undefined' ? window.devicePixelRatio || 1 : 1);
    canvas.style.width = `${wCss}px`;
    canvas.style.height = `${hCss}px`;
    canvas.width = Math.round(wCss * dpr);
    canvas.height = Math.round(hCss * dpr);
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const w = wCss;
    const h = hCss;
    ctx.fillStyle = this.themeCssVar('--bg-primary', '#0a0e17');
    ctx.fillRect(0, 0, w, h);
    if (this.roiSnapshotImg && this.roiSnapshotImg.complete && this.roiSnapshotImg.naturalWidth > 0) {
      try {
        ctx.drawImage(this.roiSnapshotImg, 0, 0, w, h);
      } catch {
        /* corrupt image — fall back to grid */
      }
    }
    ctx.strokeStyle = 'rgba(148, 163, 184, 0.25)';
    ctx.lineWidth = 1;
    const step = Math.max(32, Math.round(w / 12));
    for (let x = 0; x <= w; x += step) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, h);
      ctx.stroke();
    }
    for (let y = 0; y <= h; y += step) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(w, y);
      ctx.stroke();
    }
    const adv = this.advancedGroup();
    const roiKind = adv.controls['roi_kind'].value;
    if (roiKind === 'rect') {
      const rx = parseRoiScalar(adv.controls['roi_x']);
      const ry = parseRoiScalar(adv.controls['roi_y']);
      const rw = parseRoiScalar(adv.controls['roi_w']);
      const rh = parseRoiScalar(adv.controls['roi_h']);
      if (
        Number.isFinite(rx) &&
        Number.isFinite(ry) &&
        Number.isFinite(rw) &&
        Number.isFinite(rh) &&
        rw > 0 &&
        rh > 0
      ) {
        const px = rx * w;
        const py = ry * h;
        const pw = rw * w;
        const ph = rh * h;
        ctx.fillStyle = 'rgba(6, 182, 212, 0.12)';
        ctx.fillRect(px, py, pw, ph);
        ctx.strokeStyle = 'rgba(6, 182, 212, 0.95)';
        ctx.lineWidth = 2;
        ctx.strokeRect(px, py, pw, ph);
        const hs = 5;
        ctx.fillStyle = this.themeCssVar('--accent-cyan', '#06b6d4');
        for (const [hx, hy] of [
          [px, py],
          [px + pw, py],
          [px, py + ph],
          [px + pw, py + ph],
        ]) {
          ctx.fillRect(hx - hs, hy - hs, hs * 2, hs * 2);
        }
      }
    }
    const pts = this.polygonPoints();
    if (roiKind === 'polygon' && pts.length > 0) {
      ctx.beginPath();
      const px0 = pts[0].x * w;
      const py0 = pts[0].y * h;
      ctx.moveTo(px0, py0);
      for (let i = 1; i < pts.length; i++) {
        ctx.lineTo(pts[i].x * w, pts[i].y * h);
      }
      if (pts.length >= 3) {
        ctx.closePath();
        ctx.fillStyle = 'rgba(6, 182, 212, 0.12)';
        ctx.fill();
      }
      ctx.strokeStyle = 'rgba(6, 182, 212, 0.95)';
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.fillStyle = this.themeCssVar('--text-primary', '#e2e8f0');
      pts.forEach((p, i) => {
        const px = p.x * w;
        const py = p.y * h;
        ctx.beginPath();
        ctx.arc(px, py, 5, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = this.themeCssVar('--accent-cyan', '#06b6d4');
        ctx.lineWidth = 2;
        ctx.stroke();
        ctx.fillStyle = this.themeCssVar('--btn-on-accent-fg', '#0a0e17');
        ctx.font = '10px system-ui,sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(String(i + 1), px, py);
      });
    }
  }
}
