import {
  Component,
  ElementRef,
  OnDestroy,
  effect,
  inject,
  input,
  signal,
  viewChild,
} from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { environment } from '../../../environments/environment';
import { TokenService } from '../../core/services/token.service';

/**
 * ส่งเฟรมเว็บแคมไป ``/ws/browser-ingest/{feedId}`` — ใช้ฝังในหน้า Face Monitor / Live / พรีวิวกล้อง
 * แทนการไปหน้า ``/app/cameras/ingest/`` เท่านั้น
 */
@Component({
  selector: 'app-inline-browser-webcam-push',
  standalone: true,
  imports: [MatButtonModule, MatIconModule, TranslateModule],
  template: `
    @if (chromeless()) {
      <div class="m-0 p-0 border-0 bg-transparent">
        <video #video playsinline muted class="hidden"></video>
        @if (!drawTarget()) {
          <canvas
            #canvas
            class="w-full max-h-48 rounded-lg border bg-surface-inset"
            style="border-color: var(--border-color);"
          ></canvas>
        }
      </div>
    } @else {
      <div
        class="rounded-xl cyber-border space-y-3"
        [class]="compact() ? 'p-3' : 'p-4'"
        style="background: var(--bg-card); border-color: rgba(6, 182, 212, 0.35);"
      >
        <div class="flex items-start gap-2">
          <mat-icon class="!text-cyan-400 flex-shrink-0" [class]="compact() ? '!text-lg' : '!text-xl'">
            videocam
          </mat-icon>
          <p class="text-xs m-0 leading-relaxed flex-1" style="color: var(--text-secondary);">
            {{ 'BROWSER_INGEST.INLINE_HINT' | translate }}
          </p>
        </div>
        @if (httpsHint()) {
          <p class="text-[11px] rounded-lg p-2 border border-amber-800/40 m-0" style="color: var(--text-muted);">
            {{ 'BROWSER_INGEST.NEED_HTTPS' | translate }}
          </p>
        }
        @if (error()) {
          <p class="text-xs text-red-400 m-0">{{ error()! | translate }}</p>
        }
        <video #video playsinline muted class="hidden"></video>
        @if (!drawTarget()) {
          <canvas
            #canvas
            class="w-full rounded-lg border bg-surface-inset"
            style="border-color: var(--border-color);"
            [class.max-h-36]="compact()"
            [class.max-h-48]="!compact()"
          ></canvas>
        }
        <div class="flex flex-wrap gap-2">
          @if (!running()) {
            <button
              mat-flat-button
              type="button"
              class="!rounded-lg"
              (click)="start()"
              [disabled]="starting() || !feedId().trim()"
            >
              <mat-icon class="!text-base mr-1 align-middle">play_arrow</mat-icon>
              {{ 'BROWSER_INGEST.START' | translate }}
            </button>
          } @else {
            <button mat-stroked-button type="button" class="!rounded-lg" (click)="stop()">
              <mat-icon class="!text-base mr-1 align-middle">stop</mat-icon>
              {{ 'BROWSER_INGEST.STOP' | translate }}
            </button>
          }
        </div>
      </div>
    }
  `,
})
export class InlineBrowserWebcamPushComponent implements OnDestroy {
  private tokenService = inject(TokenService);

  /** UUID ฟีดจาก ``browser://…`` ของกล้อง */
  feedId = input<string>('');
  /** พยายามเริ่มส่งทันทีเมื่อ feedId พร้อม (บางเบราว์เซอร์อาจบล็อกจนกว่าจะกด Start) */
  autoStart = input(false);
  /** UI แคบ (มอนิเตอร์ / การ์ด) */
  compact = input(true);
  /** ไม่แสดงคำอธิบาย/ปุ่ม — ใช้กับ video wall + autoStart + drawTarget */
  chromeless = input(false);
  /** canvas ซ่อน: วาดเฟรมส่ง ingest — ไม่ทับ canvas สตรีม pipeline ด้านล่าง */
  drawTarget = input<HTMLCanvasElement | null>(null);
  /** Target frames per second sent to the worker (match pipeline ``target_fps``). */
  targetFps = input(15);

  videoRef = viewChild<ElementRef<HTMLVideoElement>>('video');
  canvasRef = viewChild<ElementRef<HTMLCanvasElement>>('canvas');

  running = signal(false);
  starting = signal(false);
  error = signal<string | null>(null);
  httpsHint = signal(
    typeof globalThis.location !== 'undefined' &&
      globalThis.location.protocol !== 'https:' &&
      !['localhost', '127.0.0.1'].includes(globalThis.location.hostname),
  );

  private ws: WebSocket | null = null;
  private stream: MediaStream | null = null;
  private rafId = 0;
  private readonly jpegQuality = 0.72;
  /** Max send rate — overridden by ``targetFps`` input (default 15). */
  private minIntervalMs = 67;

  constructor() {
    effect(() => {
      const fps = Math.max(5, Math.min(30, Math.round(this.targetFps()) || 15));
      this.minIntervalMs = Math.round(1000 / fps);
    });

    effect((onCleanup) => {
      const id = this.feedId().trim();
      const auto = this.autoStart();
      const target = this.drawTarget();
      onCleanup(() => this.stop());
      if (!id || !auto) return;
      // Parent hidden encode canvas may not be bound on the first CD pass — wait for it.
      if (!target && !this.canvasRef()?.nativeElement) {
        return;
      }
      const timer = setTimeout(() => void this.start(), 0);
      onCleanup(() => clearTimeout(timer));
    });
  }

  ngOnDestroy(): void {
    this.stop();
  }

  async start(): Promise<void> {
    const id = this.feedId().trim();
    if (!id) return;
    this.error.set(null);
    this.starting.set(true);
    const video = this.videoRef()?.nativeElement;
    const canvas = this.drawTarget() ?? this.canvasRef()?.nativeElement ?? null;
    if (!video || !canvas) {
      this.starting.set(false);
      this.error.set('Internal error');
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      this.starting.set(false);
      this.error.set('BROWSER_INGEST.UNSUPPORTED');
      return;
    }
    let openedWs: WebSocket | null = null;
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: 'user' }, width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      });
      video.srcObject = this.stream;
      await video.play();
      const ctx = canvas.getContext('2d');
      if (!ctx) throw new Error('no canvas');
      const w = video.videoWidth;
      const h = video.videoHeight;
      const maxW = 960;
      const scale = w > maxW ? maxW / w : 1;
      const nw = Math.round(w * scale);
      const nh = Math.round(h * scale);
      if (canvas.width !== nw) canvas.width = nw;
      if (canvas.height !== nh) canvas.height = nh;

      const token = this.tokenService.getToken();
      if (!token) {
        throw new Error('BROWSER_INGEST.NOT_LOGGED_IN');
      }
      const wsUrl = `${environment.wsUrl}/browser-ingest/${id}?token=${encodeURIComponent(token)}`;
      openedWs = new WebSocket(wsUrl);
      openedWs.binaryType = 'arraybuffer';
      await new Promise<void>((resolve, reject) => {
        const s = openedWs!;
        s.onopen = () => resolve();
        s.onerror = () => reject(new Error('BROWSER_INGEST.WS_FAILED'));
      });
      this.ws = openedWs;

      let lastSend = 0;
      const tick = (now: number) => {
        if (!this.running() || !this.ws || this.ws.readyState !== WebSocket.OPEN) return;
        if (now - lastSend >= this.minIntervalMs) {
          lastSend = now;
          ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
          canvas.toBlob(
            (blob) => {
              if (!blob || !this.ws || this.ws.readyState !== WebSocket.OPEN) return;
              void blob.arrayBuffer().then((buf) => this.ws!.send(buf));
            },
            'image/jpeg',
            this.jpegQuality,
          );
        }
        this.rafId = requestAnimationFrame(tick);
      };
      this.running.set(true);
      this.rafId = requestAnimationFrame(tick);
    } catch (e) {
      const msg =
        typeof e === 'object' && e !== null && 'message' in e
          ? String((e as Error).message)
          : 'BROWSER_INGEST.CAMERA_DENIED';
      this.error.set(msg.startsWith('BROWSER_') ? msg : 'BROWSER_INGEST.CAMERA_DENIED');
      if (openedWs && openedWs !== this.ws) {
        try {
          openedWs.close();
        } catch {
          /* ignore */
        }
      }
      this.cleanupMedia();
    } finally {
      this.starting.set(false);
    }
  }

  stop(): void {
    cancelAnimationFrame(this.rafId);
    this.rafId = 0;
    if (this.ws) {
      try {
        this.ws.close();
      } catch {
        /* ignore */
      }
      this.ws = null;
    }
    this.cleanupMedia();
    this.running.set(false);
  }

  private cleanupMedia(): void {
    const video = this.videoRef()?.nativeElement;
    if (video) {
      video.srcObject = null;
    }
    this.stream?.getTracks().forEach((t) => t.stop());
    this.stream = null;
  }
}
