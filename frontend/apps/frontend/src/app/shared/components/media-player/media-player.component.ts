import {
  ChangeDetectionStrategy,
  Component,
  DOCUMENT,
  ElementRef,
  inject,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { MediaStreamKind } from '../../../core/models/media-stream-kind';
import { Html5VideoSurfaceComponent } from '../html5-video-surface/html5-video-surface.component';
import { MediaStreamKindBadgeComponent } from '../media-stream-kind-badge/media-stream-kind-badge.component';
import { WsBlobCanvasComponent, WsBlobCanvasWsType } from '../ws-blob-canvas/ws-blob-canvas.component';
import { WebrtcVideoSurfaceComponent } from '../webrtc-video-surface/webrtc-video-surface.component';
import { BboxOverlayComponent } from '../bbox-overlay/bbox-overlay.component';

/**
 * ตัวเล่นกลาง: badge ประเภทสตรีม + โหมด HTML5 / canvas+WebSocket / โครง chrome อย่างเดียว (ngx-webcam)
 *
 * โปรเจกต์ ingest: ห่อ `app-inline-browser-webcam-push` ด้วยแอตทริบิวต์ `media-player-browser-ingest`
 * Overlay: องค์ประกอบที่มี `media-player-overlay`
 * เนื้อหาแบบกำหนดเองเต็มพื้นที่: `media-player-body` (ใช้กับ variant `chrome_only`)
 */
@Component({
  selector: 'app-media-player',
  standalone: true,
  imports: [
    MatButtonModule,
    MatIconModule,
    TranslateModule,
    Html5VideoSurfaceComponent,
    WsBlobCanvasComponent,
    WebrtcVideoSurfaceComponent,
    MediaStreamKindBadgeComponent,
    BboxOverlayComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div
      #fsRoot
      [class]="shellClass()"
      [style.background]="hostBg()"
      [style.min-height]="minHeight() ?? null"
      [style.border-color]="'var(--mat-sys-outline-variant)'"
    >
      <div class="shrink-0 empty:hidden bg-player-chrome">
        <ng-content select="[media-player-browser-ingest]" />
      </div>

      <div
        class="relative flex-1 min-h-0 flex flex-col"
        [class.overflow-hidden]="variant() === 'ws_canvas' || variant() === 'webrtc'"
        [class.bg-stream-stage]="variant() === 'ws_canvas' || variant() === 'webrtc'"
        [class.bg-transparent]="variant() === 'html5' || variant() === 'chrome_only'"
      >
        @if (showKindBadge() && kinds().length) {
          <div class="absolute top-3 left-3 z-30 pointer-events-none max-w-[min(100%,480px)]">
            <app-media-stream-kind-badge [kinds]="kinds()" />
          </div>
        }

        @if (showFullscreenButton()) {
          <div class="absolute top-3 right-3 z-30 flex gap-2">
            @if (wsOverlayEnabled()) {
              <button
                mat-stroked-button
                type="button"
                class="!rounded-xl !min-h-9 border-none shadow-sm"
                [style.background]="autoFrame() ? 'rgba(34, 211, 238, 0.2)' : 'rgba(10,14,23,0.5)'"
                style="color: var(--text-secondary);"
                (click)="toggleAutoFrame()"
              >
                <mat-icon class="mr-1 !text-lg" [style.color]="autoFrame() ? 'var(--accent-cyan)' : ''"
                  >center_focus_strong</mat-icon
                >
                {{ 'LIVE_VIEW.AUTO_FRAME' | translate }}
              </button>
            }
            <button
              mat-stroked-button
              type="button"
              class="!rounded-xl !min-h-9 border-none shadow-sm"
              style="background: rgba(10,14,23,0.5); color: var(--text-secondary);"
              (click)="toggleFullscreen()"
            >
              <mat-icon class="mr-1 !text-lg">{{ isFullscreen() ? 'fullscreen_exit' : 'fullscreen' }}</mat-icon>
              {{ isFullscreen() ? ('LIVE_VIEW.EXIT_FULLSCREEN' | translate) : ('LIVE_VIEW.FULLSCREEN' | translate) }}
            </button>
          </div>
        }
        <div
          class="flex flex-col w-full flex-1 min-h-0"
          [class.absolute]="variant() === 'ws_canvas' || variant() === 'webrtc'"
          [class.inset-0]="variant() === 'ws_canvas' || variant() === 'webrtc'"
          [class.relative]="variant() === 'html5' || variant() === 'chrome_only'"
          [style.transform]="variant() === 'ws_canvas' ? panZoomTransform() : null"
          [style.transition]="variant() === 'ws_canvas' ? 'transform 0.3s cubic-bezier(0.25, 1, 0.5, 1)' : null"
          [style.transform-origin]="variant() === 'ws_canvas' ? 'center center' : null"
        >
          @switch (variant()) {
          @case ('html5') {
            <app-html5-video-surface
              #html5
              [src]="html5Src()"
              [hlsMode]="html5HlsMode()"
              [controls]="html5Controls()"
              [autoplay]="html5Autoplay()"
              [muted]="html5Muted()"
              [preload]="html5Preload()"
              [hostClass]="html5HostClass()"
              [hostBg]="html5HostBg()"
              [videoClass]="html5VideoClass()"
              (videoLoadstart)="html5Loadstart.emit($event)"
              (videoCanplay)="html5Canplay.emit($event)"
              (videoLoadedmetadata)="html5Loadedmetadata.emit($event)"
              (videoTimeupdate)="html5Timeupdate.emit($event)"
              (videoError)="html5Error.emit($event)"
              (videoEnded)="html5Ended.emit()"
            />
          }
          @case ('webrtc') {
            <!-- Fill the surface like the ws-canvas (NOT the html5 clip-player
                 classes, whose max-h-72 shrinks the live video) so the native
                 video lands object-contain in the same box the bbox-overlay
                 canvas uses for its letterbox math — otherwise boxes misalign. -->
            <app-webrtc-video-surface
              #webrtc
              [url]="webrtcUrl()"
              [muted]="html5Muted()"
              [controls]="html5Controls()"
              hostClass="absolute inset-0 flex items-center justify-center"
              [hostBg]="html5HostBg()"
              videoClass="w-full h-full object-contain"
              (connected)="webrtcConnected.emit()"
              (videoError)="webrtcError.emit($event)"
            />
          }
          @case ('chrome_only') {
            <div class="relative flex-1 min-h-0 overflow-hidden flex flex-col">
              <ng-content select="[media-player-body]" />
            </div>
          }
          @default {
            <app-ws-blob-canvas
              #wsCanvas
              [connectionId]="wsConnectionId()"
              [wsType]="wsType()"
              [streamTimeoutMs]="wsStreamTimeoutMs()"
              [kinds]="[]"
              [surfaceClass]="wsSurfaceClass()"
              [canvasClass]="wsCanvasClass()"
              [overlayEnabled]="wsOverlayEnabled()"
              (framesTick)="framesTick.emit($event)"
              (firstFrame)="firstFrame.emit()"
              (streamTimedOut)="streamTimedOut.emit()"
              (streamError)="streamError.emit()"
            />
          }
        }
        @if (wsOverlayEnabled() && wsConnectionId()) {
          <app-bbox-overlay
            [multiplexed]="variant() === 'ws_canvas'"
            [detectionFrame]="(variant() === 'ws_canvas' ? wsCanvas()?.latestDetectionFrame() : null) ?? null"
            [videoFrameW]="variant() === 'ws_canvas' ? (wsCanvas()?.videoFrameW() ?? 0) : (webrtcSurface()?.videoWidth() ?? 0)"
            [videoFrameH]="variant() === 'ws_canvas' ? (wsCanvas()?.videoFrameH() ?? 0) : (webrtcSurface()?.videoHeight() ?? 0)"
            [connectionId]="wsConnectionId()"
            [enabled]="variant() === 'ws_canvas' ? (wsCanvas()?.detectionOverlayActive() ?? false) : true"
            [metaDelayMs]="variant() === 'webrtc' ? webrtcOverlayDelayMs() : 0"
            (targetViewPort)="onTargetViewPort($event)"
          />
        }
        </div>
        @if (showScanLine()) {
          <div class="ivap-media-scanline" aria-hidden="true"></div>
        }
        <ng-content select="[media-player-overlay]" />
      </div>
    </div>
  `,
})
export class MediaPlayerComponent {
  private document = inject(DOCUMENT);

  fsRoot = viewChild<ElementRef<HTMLDivElement>>('fsRoot');
  wsCanvas = viewChild<WsBlobCanvasComponent>('wsCanvas');
  html5Surface = viewChild(Html5VideoSurfaceComponent);
  webrtcSurface = viewChild(WebrtcVideoSurfaceComponent);

  variant = input<'ws_canvas' | 'html5' | 'chrome_only' | 'webrtc'>('ws_canvas');
  kinds = input<MediaStreamKind[]>([]);
  /** ปิดมุมซ้ายบน (เช่น video wall ต้องการเฟรมเต็มไม่มีป้าย) */
  showKindBadge = input(true);
  shellClass = input(
    'rounded-xl overflow-hidden border relative flex flex-col shadow-lg',
  );
  hostBg = input<string | undefined>('var(--media-viewport-bg)');
  minHeight = input<string | undefined>(undefined);
  showFullscreenButton = input(false);
  isFullscreen = input(false);
  /** Drifting "CCTV monitor" scan line — live surfaces only (not recorded playback). */
  showScanLine = input(false);

  wsConnectionId = input('');
  wsType = input<WsBlobCanvasWsType>('pipeline');
  wsStreamTimeoutMs = input<number | null>(null);
  wsSurfaceClass = input('relative w-full h-full min-h-0 flex items-center justify-center');
  wsCanvasClass = input('w-full h-full object-contain select-none');
  /** Render the smooth animated detection bbox overlay over the WS canvas. */
  wsOverlayEnabled = input(false);

  html5Src = input<string | null>(null);
  /** HLS: auto = ใช้ hls.js เมื่อ URL เป็น .m3u8; force/off ดูที่ Html5VideoSurface */
  html5HlsMode = input<'auto' | 'force' | 'off'>('auto');
  html5Controls = input(true);
  html5Autoplay = input(false);
  html5Muted = input(false);
  html5Preload = input<'none' | 'metadata' | 'auto'>('metadata');
  html5HostClass = input('');
  html5HostBg = input<string | undefined>(undefined);
  html5VideoClass = input('w-full max-h-72 object-contain bg-stream-stage');

  html5Loadstart = output<Event>();
  html5Canplay = output<Event>();
  html5Loadedmetadata = output<Event>();
  html5Timeupdate = output<Event>();
  html5Error = output<Event>();
  /** Emitted เมื่อ video เล่นจบ — ใช้สำหรับ auto-play next clip */
  html5Ended = output<void>();

  framesTick = output<number>();
  firstFrame = output<void>();
  streamTimedOut = output<void>();
  streamError = output<void>();

  webrtcUrl = input<string>('');
  /** Delay (ms) applied to bbox overlay metadata in WebRTC mode to match video latency. */
  webrtcOverlayDelayMs = input(0);
  webrtcConnected = output<void>();
  webrtcError = output<string>();

  autoFrame = signal(false);
  panZoomTransform = signal('');

  toggleAutoFrame() {
    this.autoFrame.set(!this.autoFrame());
    if (!this.autoFrame()) {
      this.panZoomTransform.set('');
    }
  }

  onTargetViewPort(viewport: {cx: number, cy: number, scale: number} | null) {
    if (!this.autoFrame() || !viewport) {
      if (!this.autoFrame() && this.panZoomTransform()) {
        this.panZoomTransform.set('');
      }
      return;
    }
    this.panZoomTransform.set(`scale(${viewport.scale}) translate(${(0.5 - viewport.cx) * 100}%, ${(0.5 - viewport.cy) * 100}%)`);
  }

  nativeCanvas(): HTMLCanvasElement | null {
    return this.wsCanvas()?.nativeCanvas() ?? null;
  }

  nativeVideo(): HTMLVideoElement | null {
    if (this.variant() === 'webrtc') {
      return this.webrtcSurface()?.nativeVideo() ?? null;
    }
    return this.html5Surface()?.nativeVideo() ?? null;
  }

  /** Worker is publishing clean-stream overlay metadata (``baked: false``). */
  overlayMetaActive(): boolean {
    return this.wsCanvas()?.detectionOverlayActive() ?? false;
  }

  fullscreenElement(): HTMLElement | null {
    return this.fsRoot()?.nativeElement ?? null;
  }

  toggleFullscreen(): void {
    const el = this.fullscreenElement();
    if (!el) return;
    if (!this.document.fullscreenElement) {
      el.requestFullscreen?.().catch(() => undefined);
    } else {
      this.document.exitFullscreen?.().catch(() => undefined);
    }
  }
}
