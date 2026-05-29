import {
  ChangeDetectionStrategy,
  Component,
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
import { EMPTY, catchError, distinctUntilChanged, finalize, switchMap, timeout, TimeoutError } from 'rxjs';
import { MediaStreamKind } from '../../../core/models/media-stream-kind';
import { clearCanvas2d, drawBlobToCanvas } from '../../../core/utils/draw-blob-to-canvas';
import { WebSocketService } from '../../../core/services/websocket.service';
import { MediaStreamKindBadgeComponent } from '../media-stream-kind-badge/media-stream-kind-badge.component';
import { BboxOverlayComponent } from '../bbox-overlay/bbox-overlay.component';

export type WsBlobCanvasWsType = 'pipeline' | 'camera_preview';

@Component({
  selector: 'app-ws-blob-canvas',
  standalone: true,
  imports: [MatIconModule, MatProgressSpinnerModule, TranslateModule, MediaStreamKindBadgeComponent, BboxOverlayComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="relative w-full h-full min-h-0 flex items-center justify-center" [class]="surfaceClass()">
      @if (kinds().length) {
        <app-media-stream-kind-badge [kinds]="kinds()" class="absolute top-2 left-2 z-20 pointer-events-none" />
      }
      <canvas #cv [class]="canvasClass()"></canvas>
      @if (overlayEnabled() && wsType() === 'pipeline' && connectionId()) {
        <app-bbox-overlay [connectionId]="connectionId()" [enabled]="overlayEnabled()" />
      }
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
          <mat-icon class="!text-6xl !w-16 !h-16 mb-3" style="color: var(--text-muted);">videocam_off</mat-icon>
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
          this.framesTick.emit(0);
          if (!id) {
            this.pending.set(false);
            return EMPTY;
          }
          this.pending.set(true);
          const base$ =
            this.wsType() === 'pipeline' ? this.ws.connectStream(id) : this.ws.connectCameraPreview(id);
          const ms = this.streamTimeoutMs();
          const guarded$ =
            ms != null && ms > 0
              ? base$.pipe(
                  timeout({ first: ms }),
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
        next: (blob) => void this.onBlob(blob),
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

  private async onBlob(blob: Blob): Promise<void> {
    const canvas = this.cv()?.nativeElement;
    try {
      await drawBlobToCanvas(canvas, blob);
      const next = this.framesReceived() + 1;
      this.framesReceived.set(next);
      this.framesTick.emit(next);
      if (next === 1) {
        this.firstFrame.emit();
      }
      this.pending.set(false);
    } catch {
      this.pending.set(false);
    }
  }
}
