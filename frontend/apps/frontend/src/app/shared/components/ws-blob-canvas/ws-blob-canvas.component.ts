import {
  ChangeDetectionStrategy,
  Component,
  computed,
  DestroyRef,
  ElementRef,
  inject,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { TranslateModule } from '@ngx-translate/core';
import {
  EMPTY,
  Observable,
  catchError,
  defer,
  distinctUntilChanged,
  filter,
  finalize,
  map,
  retry,
  switchMap,
  throwError,
  timeout,
  timer,
  TimeoutError,
} from 'rxjs';
import { MediaStreamKind } from '../../../core/models/media-stream-kind';
import { BboxOverlayFrame } from '../../../core/models/bbox-overlay.model';
import { clearCanvas2d, drawBlobToCanvas } from '../../../core/utils/draw-blob-to-canvas';
import { WebSocketService } from '../../../core/services/websocket.service';
import { MediaStreamKindBadgeComponent } from '../media-stream-kind-badge/media-stream-kind-badge.component';

export type WsBlobCanvasWsType = 'pipeline' | 'camera_preview';

/** First-frame timeout retries (wall / grid thumbs) — do not die forever after one miss. */
const STREAM_TIMEOUT_MAX_RETRIES = 5;
const STREAM_TIMEOUT_BASE_DELAY_MS = 1_000;
const STREAM_TIMEOUT_MAX_DELAY_MS = 15_000;

@Component({
  selector: 'app-ws-blob-canvas',
  standalone: true,
  imports: [MatIconModule, MatProgressSpinnerModule, TranslateModule, MediaStreamKindBadgeComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="relative w-full h-full min-h-0 flex items-center justify-center" [class]="surfaceClass()">
      @if (kinds().length) {
        <app-media-stream-kind-badge [kinds]="kinds()" class="absolute top-2 left-2 z-20 pointer-events-none" />
      }
      <canvas #cv [class]="canvasClass()"></canvas>
      @if (showAwaitingOverlay()) {
        <div
          class="absolute inset-0 z-10 flex flex-col items-center justify-center px-6"
          style="background: rgba(10, 14, 23, 0.92);"
        >
          <mat-progress-spinner
            mode="indeterminate"
            diameter="48"
            style="--mdc-circular-progress-active-indicator-color: var(--accent-cyan);"
          />
          <p class="text-sm mt-4 text-center" style="color: var(--text-muted);">
            {{ 'LIVE_VIEW.CONNECTING' | translate }}
          </p>
        </div>
      } @else if (showNoSignalOverlay()) {
        <div
          class="absolute inset-0 z-10 flex flex-col items-center justify-center px-6"
          style="background: rgba(10, 14, 23, 0.92);"
        >
          <span class="icon-tile icon-tile--4xl block mx-auto mb-3" style="color: var(--text-muted);"><mat-icon>videocam_off</mat-icon></span>
          <p class="text-sm text-center max-w-md" style="color: var(--text-muted);">
            {{ 'LIVE_VIEW.NO_STREAM' | translate }}
          </p>
        </div>
      }
    </div>
  `,
})
export class WsBlobCanvasComponent {
  private ws = inject(WebSocketService);
  private destroyRef = inject(DestroyRef);

  private cv = viewChild<ElementRef<HTMLCanvasElement>>('cv');

  /** pipeline id หรือ preview_session_id ตาม wsType */
  connectionId = input('', { transform: (v: string) => (v ?? '').trim() });
  wsType = input<WsBlobCanvasWsType>('pipeline');
  /** ถ้ามีค่า จะ timeout ที่เฟรมแรก */
  streamTimeoutMs = input<number | null>(null);
  kinds = input<MediaStreamKind[]>([]);
  surfaceClass = input('w-full h-full');
  canvasClass = input('w-full h-full object-contain select-none');
  /** Render the smooth, animated detection bbox overlay on top of the stream. */
  overlayEnabled = input(false);

  /** จำนวนเฟรมที่ถอดรหัสสำเร็จ (รีเซ็ตเมื่อเปลี่ยน connection) */
  readonly framesReceived = signal(0);
  /** กำลังรอเฟรมแรกหลังเชื่อมต่อ */
  readonly pending = signal(false);
  /** Latest detection metadata from the multiplexed pipeline stream WS. */
  readonly latestDetectionFrame = signal<BboxOverlayFrame | null>(null);
  /** Bitmap size of the last decoded video frame (for letterbox alignment). */
  readonly videoFrameW = signal(0);
  readonly videoFrameH = signal(0);
  /** Wait for fresh video frames after overlay metadata before drawing (avoids baked JPEG flash). */
  private readonly awaitingVideoSync = signal(false);
  private readonly overlaySessionPrimed = signal(false);
  private readonly framesSinceMeta = signal(0);
  private static readonly FRAMES_REQUIRED_AFTER_META = 1;
  /** Drop stale JPEG decodes when WS delivers faster than draw. */
  private blobDrawGen = 0;
  private decodeInFlight = false;
  private pendingBlob: Blob | null = null;
  private static readonly CANVAS_WAIT_MAX_RAF = 120;

  /** True when worker sends overlay metadata and video canvas is synced to a clean frame. */
  readonly detectionOverlayActive = computed(() => {
    const f = this.latestDetectionFrame();
    if (f == null || f.baked !== false) return false;
    return !this.awaitingVideoSync();
  });

  /** ส่งจำนวนเฟรมสะสมหลังวาดแต่ละครั้ง */
  framesTick = output<number>();
  /** เฟรมแรกหลังต่อสตรีมรอบนี้ */
  firstFrame = output<void>();
  streamTimedOut = output<void>();
  streamError = output<void>();

  constructor() {
    toObservable(this.connectionId)
      .pipe(
        distinctUntilChanged(),
        switchMap((id) => {
          this.clearCanvas();
          this.framesReceived.set(0);
          this.latestDetectionFrame.set(null);
          this.videoFrameW.set(0);
          this.videoFrameH.set(0);
          this.awaitingVideoSync.set(false);
          this.overlaySessionPrimed.set(false);
          this.framesSinceMeta.set(0);
          this.blobDrawGen = 0;
          this.pendingBlob = null;
          this.decodeInFlight = false;
          this.framesTick.emit(0);
          if (!id) {
            this.pending.set(false);
            return EMPTY;
          }
          this.pending.set(true);
          const expectedPipelineId = id;
          const base$ =
            this.wsType() === 'pipeline'
              ? this.ws.connectPipelineStream(id).pipe(
                  map((msg) => {
                    if (msg.kind === 'detections') {
                      const frame = msg.frame;
                      if (
                        frame.pipeline_id &&
                        frame.pipeline_id !== expectedPipelineId
                      ) {
                        return null;
                      }
                      this.latestDetectionFrame.set(frame);
                      if (frame.baked === false) {
                        // Start sync only once — stream-rate metadata must not reset the counter.
                        if (!this.overlaySessionPrimed() && !this.awaitingVideoSync()) {
                          this.framesSinceMeta.set(0);
                          this.awaitingVideoSync.set(true);
                        }
                      } else {
                        this.overlaySessionPrimed.set(false);
                        this.awaitingVideoSync.set(false);
                        this.framesSinceMeta.set(0);
                      }
                      return null;
                    }
                    return msg.blob;
                  }),
                  filter((blob): blob is Blob => blob instanceof Blob),
                )
              : this.ws.connectCameraPreview(id);
          const ms = this.streamTimeoutMs();
          const guarded$: Observable<Blob> =
            ms != null && ms > 0
              ? defer(() => {
                  this.pending.set(true);
                  return base$.pipe(timeout({ first: ms }));
                }).pipe(
                  retry({
                    count: STREAM_TIMEOUT_MAX_RETRIES,
                    delay: (err, retryCount) => {
                      if (!(err instanceof TimeoutError)) {
                        return throwError(() => err);
                      }
                      // Soft signal each miss; keep reconnecting with backoff.
                      this.streamTimedOut.emit();
                      this.pending.set(true);
                      const delayMs = Math.min(
                        STREAM_TIMEOUT_BASE_DELAY_MS * 2 ** Math.max(0, retryCount - 1),
                        STREAM_TIMEOUT_MAX_DELAY_MS,
                      );
                      return timer(delayMs);
                    },
                  }),
                  catchError((err) => {
                    if (err instanceof TimeoutError) {
                      this.streamTimedOut.emit();
                    } else {
                      this.streamError.emit();
                    }
                    this.pending.set(false);
                    return EMPTY;
                  }),
                )
              : base$.pipe(
                  catchError(() => {
                    this.streamError.emit();
                    this.pending.set(false);
                    return EMPTY;
                  }),
                );
          return guarded$.pipe(
            finalize(() => {
              if (this.framesReceived() === 0) {
                this.pending.set(false);
              }
            }),
          );
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (blob) => this.enqueueBlob(blob),
        error: () => {
          this.pending.set(false);
          this.streamError.emit();
        },
      });
  }

  nativeCanvas(): HTMLCanvasElement | null {
    return this.cv()?.nativeElement ?? null;
  }

  showAwaitingOverlay(): boolean {
    return this.pending() && this.framesReceived() === 0 && !!this.connectionId().trim();
  }

  /** มี id แต่ยังไม่มีเฟรม และไม่ใช่สถานะกำลังรอ (เช่น WS จบ / ไปป์ไลน์หยุด) */
  showNoSignalOverlay(): boolean {
    const id = this.connectionId().trim();
    return !!id && !this.pending() && this.framesReceived() === 0;
  }

  private clearCanvas(): void {
    clearCanvas2d(this.cv()?.nativeElement);
  }

  private enqueueBlob(blob: Blob): void {
    if (this.decodeInFlight) {
      this.pendingBlob = blob;
      this.blobDrawGen += 1;
      return;
    }
    void this.decodeBlobChain(blob);
  }

  private async decodeBlobChain(initial: Blob): Promise<void> {
    this.decodeInFlight = true;
    let blob: Blob | null = initial;
    let canvasWaitRaf = 0;
    try {
      while (blob) {
        const gen = ++this.blobDrawGen;
        const canvas = this.cv()?.nativeElement;
        if (!canvas) {
          canvasWaitRaf += 1;
          if (canvasWaitRaf > WsBlobCanvasComponent.CANVAS_WAIT_MAX_RAF) {
            this.pending.set(false);
            return;
          }
          await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
          continue;
        }
        canvasWaitRaf = 0;
        await drawBlobToCanvas(canvas, blob);
        if (gen !== this.blobDrawGen) {
          blob = this.pendingBlob;
          this.pendingBlob = null;
          continue;
        }
        if (this.awaitingVideoSync()) {
          const next = this.framesSinceMeta() + 1;
          this.framesSinceMeta.set(next);
          if (next >= WsBlobCanvasComponent.FRAMES_REQUIRED_AFTER_META) {
            this.awaitingVideoSync.set(false);
            this.overlaySessionPrimed.set(true);
          }
        }
        if (canvas.width > 0 && canvas.height > 0) {
          this.videoFrameW.set(canvas.width);
          this.videoFrameH.set(canvas.height);
        }
        const nextCount = this.framesReceived() + 1;
        this.framesReceived.set(nextCount);
        this.framesTick.emit(nextCount);
        if (nextCount === 1) {
          this.firstFrame.emit();
        }
        this.pending.set(false);
        blob = this.pendingBlob;
        this.pendingBlob = null;
      }
    } catch {
      this.pending.set(false);
    } finally {
      this.decodeInFlight = false;
      if (this.pendingBlob) {
        const next = this.pendingBlob;
        this.pendingBlob = null;
        void this.decodeBlobChain(next);
      }
    }
  }
}
