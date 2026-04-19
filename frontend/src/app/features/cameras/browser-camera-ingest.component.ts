import {
  Component,
  DestroyRef,
  ElementRef,
  OnDestroy,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { combineLatest, distinctUntilChanged, map } from 'rxjs';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { environment } from '../../../environments/environment';
import { TokenService } from '../../core/services/token.service';

@Component({
  selector: 'app-browser-camera-ingest',
  standalone: true,
  imports: [MatButtonModule, MatIconModule, TranslateModule, RouterLink],
  template: `
    <div class="mx-auto max-w-lg p-4 space-y-4" style="color: var(--text-primary);">
      <a routerLink="/app/cameras" class="text-sm inline-flex items-center gap-1" style="color: var(--accent-cyan);">
        <mat-icon class="!w-4 !h-4 !text-base">arrow_back</mat-icon>
        {{ 'BROWSER_INGEST.BACK' | translate }}
      </a>
      <h1 class="text-xl font-semibold">{{ 'BROWSER_INGEST.TITLE' | translate }}</h1>
      <p class="text-sm" style="color: var(--text-secondary);">{{ 'BROWSER_INGEST.HINT' | translate }}</p>
      @if (httpsHint()) {
        <p class="text-xs rounded-lg p-2 border border-amber-800/40" style="color: var(--text-muted);">
          {{ 'BROWSER_INGEST.NEED_HTTPS' | translate }}
        </p>
      }
      @if (error()) {
        <p class="text-sm text-red-400">{{ error()! | translate }}</p>
      }
      <video #video playsinline muted class="hidden"></video>
      <canvas #canvas class="w-full max-h-[50vh] rounded-lg border border-cyan-900/40 bg-black/40"></canvas>
      <div class="flex flex-wrap gap-2">
        @if (!running()) {
          <button mat-flat-button type="button" (click)="start()" [disabled]="starting() || !feedId()">
            {{ 'BROWSER_INGEST.START' | translate }}
          </button>
        } @else {
          <button mat-stroked-button type="button" (click)="stop()">
            {{ 'BROWSER_INGEST.STOP' | translate }}
          </button>
        }
      </div>
    </div>
  `,
})
export class BrowserCameraIngestComponent implements OnDestroy {
  private route = inject(ActivatedRoute);
  private destroyRef = inject(DestroyRef);
  private tokenService = inject(TokenService);

  videoRef = viewChild<ElementRef<HTMLVideoElement>>('video');
  canvasRef = viewChild<ElementRef<HTMLCanvasElement>>('canvas');

  feedId = signal('');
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
  private readonly minIntervalMs = 180;

  constructor() {
    combineLatest([this.route.paramMap, this.route.queryParamMap])
      .pipe(
        map(([pm, qm]) => ({
          id: pm.get('feedId') ?? '',
          autostart: qm.get('autostart') === '1' || qm.get('autostart') === 'true',
        })),
        distinctUntilChanged((a, b) => a.id === b.id && a.autostart === b.autostart),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe(({ id, autostart }) => {
        this.feedId.set(id);
        this.stop();
        if (id && autostart) {
          queueMicrotask(() => void this.start());
        }
      });
  }

  ngOnDestroy(): void {
    this.stop();
  }

  async start(): Promise<void> {
    const id = this.feedId();
    if (!id) return;
    this.error.set(null);
    this.starting.set(true);
    const video = this.videoRef()?.nativeElement;
    const canvas = this.canvasRef()?.nativeElement;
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
        /* โน้ตบุ๊กส่วนใหญ่มีแค่กล้องหน้า — ideal environment มักไม่เหมาะ */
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
      canvas.width = Math.round(w * scale);
      canvas.height = Math.round(h * scale);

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
              blob.arrayBuffer().then((buf) => this.ws!.send(buf));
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
