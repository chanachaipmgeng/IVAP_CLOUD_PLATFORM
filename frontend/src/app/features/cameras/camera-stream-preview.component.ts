import {
  afterNextRender,
  Component,
  computed,
  DestroyRef,
  inject,
  input,
  OnDestroy,
  signal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { filter, interval, switchMap, take } from 'rxjs';
import { parseBrowserFeedId } from '../../core/utils/browser-feed';
import { isDirectHttpPlayableStream } from '../../core/utils/camera-stream';
import { InlineBrowserWebcamPushComponent } from './inline-browser-webcam-push.component';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { ToastrService } from 'ngx-toastr';
import { CameraService } from '../../core/services/camera.service';
import { MediaStreamKind } from '../../core/models/media-stream-kind';
import { MediaPlayerComponent } from '../../shared/components/media-player/media-player.component';
import { TranslateModule, TranslateService } from '@ngx-translate/core';

/** ทดสอบพรีวิวสตรีม (Worker + WS) — ใช้ใน Camera dialog และ Preview dialog */
@Component({
  selector: 'app-camera-stream-preview',
  standalone: true,
  imports: [MatButtonModule, MatIconModule, InlineBrowserWebcamPushComponent, MediaPlayerComponent, TranslateModule],
  template: `
    <div
      class="overflow-hidden"
      [class.rounded-xl]="!embedInCard()"
      [class.cyber-border]="!embedInCard()"
      [class.rounded-lg]="embedInCard()"
      [style.border-color]="embedInCard() ? 'transparent' : 'var(--border-color)'"
      [style.background]="embedInCard() ? 'transparent' : 'var(--bg-card)'"
    >
      @if (!embedInCard()) {
        <div class="px-3 pt-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <p class="text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">
              {{ sectionTitle() }}
            </p>
            <p class="text-[11px] mt-0.5" style="color: var(--text-muted);">
              @if (isBrowserProtocol()) {
                {{ 'CAMERAS.PREVIEW.BROWSER_NOTE' | translate }}
              } @else {
                {{ 'CAMERAS.PREVIEW.WORKER_NOTE' | translate }}
              }
            </p>
          </div>
          @if (previewHasFrame()) {
            <span class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-medium status-live">
              <mat-icon class="!text-sm !w-3.5 !h-3.5" style="color: var(--accent-green);">check_circle</mat-icon>
              {{ 'CAMERAS.PREVIEW.CONNECTED_PREVIEWING' | translate }}
            </span>
          }
          @if (previewRunning() && !previewHasFrame()) {
            <span
              class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-medium"
              style="background: rgba(6,182,212,0.12); color: var(--accent-cyan);"
            >
              <mat-icon class="!text-sm !w-3.5 !h-3.5 animate-spin">sync</mat-icon>
              {{ 'CAMERAS.PREVIEW.CONNECTING' | translate }}
            </span>
          }
        </div>
      }

      <div
        class="aspect-video bg-stream-stage flex items-center justify-center relative overflow-hidden min-h-[200px]"
        [class.mx-3]="!embedInCard()"
        [class.mb-3]="!embedInCard()"
        [class.cursor-pointer]="embedIdleTapEnabled()"
        (click)="onEmbedViewportTap($event)"
      >
        @if (isBrowserProtocol()) {
          <app-media-player
            variant="chrome_only"
            [kinds]="browserPreviewKinds()"
            [shellClass]="previewPlayerShellClass"
            [hostBg]="'var(--media-viewport-bg)'"
          >
            <div
              media-player-body
              class="h-full w-full overflow-hidden"
              [class.absolute]="!embedInCard()"
              [class.inset-0]="!embedInCard()"
              [class.flex]="embedInCard()"
              [class.flex-col]="embedInCard()"
              [class.items-center]="embedInCard()"
              [class.justify-center]="embedInCard()"
              [class.p-2]="embedInCard()"
            >
              @if (browserFeedIdForInline()) {
                <app-inline-browser-webcam-push
                  #browserPush
                  class="block w-full h-full min-h-0"
                  [feedId]="browserFeedIdForInline()!"
                  [autoStart]="autoStartPreview()"
                  [compact]="embedInCard()"
                  [chromeless]="!embedInCard()"
                />
              } @else {
                <div class="text-center px-4 py-8 max-w-md">
                  <mat-icon class="!text-4xl !w-10 !h-10 mb-2" style="color: #fbbf24;">warning</mat-icon>
                  <p class="text-xs leading-relaxed" style="color: var(--text-muted);">
                    {{ 'CAMERAS.PREVIEW.NO_BROWSER_VALUE' | translate }}
                  </p>
                </div>
              }
            </div>
          </app-media-player>
        } @else if (useDirectHtml5()) {
          <app-media-player
            #capturePlayer
            variant="html5"
            [kinds]="[]"
            [showKindBadge]="false"
            [shellClass]="previewPlayerShellClass + ' flex flex-col min-h-0'"
            [hostBg]="'var(--media-viewport-bg)'"
            [html5Src]="streamUrl().trim()"
            [html5Autoplay]="true"
            [html5Muted]="true"
            [html5Controls]="!embedInCard()"
            [html5Preload]="'auto'"
            [html5HlsMode]="forceHls() ? 'force' : 'auto'"
            [html5HostClass]="'absolute inset-0 w-full h-full min-h-0 flex items-stretch justify-stretch'"
            [html5VideoClass]="
              embedInCard() ? 'w-full h-full min-h-0 object-cover bg-stream-stage' : 'w-full h-full min-h-0 object-contain bg-stream-stage'
            "
            (html5Error)="onDirectHtml5Error($event)"
          />
        } @else if (previewSessionId(); as sid) {
          <app-media-player
            #capturePlayer
            variant="ws_canvas"
            [kinds]="workerPreviewKinds"
            [showKindBadge]="false"
            [shellClass]="previewPlayerShellClass + ' flex flex-col min-h-0'"
            [hostBg]="'var(--media-viewport-bg)'"
            [wsType]="'camera_preview'"
            [wsConnectionId]="sid"
            [wsStreamTimeoutMs]="30000"
            [wsSurfaceClass]="'relative w-full h-full min-h-0 flex items-center justify-center'"
            [wsCanvasClass]="embedInCard() ? 'w-full h-full object-cover select-none' : 'w-full h-full object-contain'"
            (firstFrame)="onPreviewFirstFrame()"
            (streamTimedOut)="onPreviewStreamTimeout()"
            (streamError)="onPreviewStreamError()"
          >
            <div media-player-overlay class="absolute inset-0 pointer-events-none z-20">
              @if (previewHasFrame()) {
                <div
                  class="absolute top-2 left-2 flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-medium"
                  style="background: rgba(239,68,68,0.85); color: white;"
                >
                  <span class="w-1.5 h-1.5 rounded-full bg-white animate-pulse"></span> LIVE
                </div>
              }
            </div>
          </app-media-player>
        } @else {
          <app-media-player
            variant="chrome_only"
            [kinds]="workerPreviewKinds"
            [shellClass]="previewPlayerShellClass"
            [hostBg]="'var(--media-viewport-bg)'"
          >
            <div
              media-player-body
              class="h-full w-full flex flex-col items-center justify-center text-center px-4 py-8 pointer-events-none"
            >
              <mat-icon class="!text-4xl !w-10 !h-10 mb-1" style="color: var(--text-muted);">videocam_off</mat-icon>
              @if (embedInCard()) {
                <p class="text-xs font-medium" style="color: var(--text-secondary);">{{ 'CAMERAS.PREVIEW.TAP_TO_PREVIEW' | translate }}</p>
                <p class="text-[10px] mt-1" style="color: var(--text-muted);">{{ 'CAMERAS.PREVIEW.RTSP_NOTE' | translate }}</p>
              } @else {
                <p class="text-xs" style="color: var(--text-muted);">
                  {{ autoStartPreview() ? ('CAMERAS.PREVIEW.STARTING' | translate) : ('CAMERAS.PREVIEW.PRESS_BUTTON_TO_TEST' | translate) }}
                </p>
              }
            </div>
          </app-media-player>
        }
        @if (embedInCard() && previewStarting()) {
          <div
            class="absolute inset-0 z-25 flex flex-col items-center justify-center px-4 text-center pointer-events-none"
            style="background: rgba(10, 14, 23, 0.75);"
          >
            <mat-icon class="!text-4xl !w-10 !h-10 mb-2 animate-spin" style="color: var(--accent-cyan);">sync</mat-icon>
            <p class="text-xs" style="color: var(--text-muted);">{{ 'CAMERAS.PREVIEW.CONNECTING' | translate }}</p>
          </div>
        }
        @if (embedInCard() && previewError()) {
          <div
            class="absolute inset-0 z-30 flex flex-col items-center justify-center px-4 text-center pointer-events-none"
            style="background: rgba(10, 14, 23, 0.88);"
          >
            <mat-icon class="!text-4xl !w-10 !h-10 mb-2" style="color: #fbbf24;">error_outline</mat-icon>
            <p class="text-xs leading-relaxed max-w-xs" style="color: var(--text-secondary);">{{ previewError() }}</p>
          </div>
        }
      </div>
      @if (!isBrowserProtocol() && !embedInCard()) {
        <div class="flex flex-wrap gap-2 px-3 pb-3">
          @if (previewRunning()) {
            <button mat-stroked-button type="button" class="!rounded-lg" (click)="togglePreview()" [disabled]="!streamUrl().trim()">
              <mat-icon class="!text-lg mr-1 align-middle">stop</mat-icon>
              <span class="align-middle">{{ 'CAMERAS.PREVIEW.STOP_TEST' | translate }}</span>
            </button>
          } @else {
            <button mat-stroked-button type="button" class="!rounded-lg" (click)="togglePreview()" [disabled]="startDisabled()">
              <mat-icon class="!text-lg mr-1 align-middle">play_arrow</mat-icon>
              <span class="align-middle">{{ 'CAMERAS.PREVIEW.TEST_CONNECTION_AND_PREVIEW' | translate }}</span>
            </button>
          }
        </div>
      }
      @if (!isBrowserProtocol() && embedInCard() && previewRunning()) {
        <div class="flex justify-end px-2 pb-2 -mt-1">
          <button
            mat-stroked-button
            type="button"
            class="!rounded-lg !min-h-8 !text-[11px] !px-2"
            (click)="togglePreview(); $event.stopPropagation()"
          >
            <mat-icon class="!text-base mr-1 align-middle">stop</mat-icon>
            {{ 'CAMERAS.PREVIEW.STOP_PREVIEW' | translate }}
          </button>
        </div>
      }
    </div>
  `,
})
export class CameraStreamPreviewComponent implements OnDestroy {
  private cameraService = inject(CameraService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private destroyRef = inject(DestroyRef);

  /** Bump to cancel in-flight preview status polling. */
  private previewStatusPollGen = 0;

  private capturePlayer = viewChild<MediaPlayerComponent>('capturePlayer');
  private browserPush = viewChild<InlineBrowserWebcamPushComponent>('browserPush');

  readonly workerPreviewKinds = [MediaStreamKind.CameraWorkerPreview];

  streamUrl = input<string>('');
  protocol = input<string>('rtsp');
  companyId = input<string | undefined>(undefined);
  forceHls = input(false);
  sectionTitle = input<string>('ทดสอบการเชื่อมต่อและพรีวิว');
  autoStartPreview = input(false);
  /** ใช้บนการ์ดที่มี cyber-border อยู่แล้ว — ตัดกรอบ/พื้นหลังชั้นนอกซ้ำ */
  embedInCard = input(false);

  isBrowserProtocol = computed(() => this.protocol().toLowerCase() === 'browser');

  /** เล่นผ่าน `<video>` ในเบราว์เซอร์ได้ทันที (http/https) — ไม่เปิด worker preview */
  useDirectHtml5 = computed(() => {
    if (this.isBrowserProtocol()) return false;
    return isDirectHttpPlayableStream(this.streamUrl(), this.protocol());
  });

  /** ไม่ใส่ rounded — ให้ชั้นนอก (การ์ด / root) เป็นคนตัดมุมอย่างเดียว */
  readonly previewPlayerShellClass =
    'absolute inset-0 w-full h-full overflow-hidden flex flex-col min-h-0';

  /** RTSP/RTMP worker preview บนการ์ด — แตะพื้นที่ aspect-video ทั้งใบ */
  embedIdleTapEnabled = computed(
    () =>
      this.embedInCard() &&
      !this.previewRunning() &&
      !this.previewStarting() &&
      !this.isBrowserProtocol() &&
      !this.useDirectHtml5() &&
      !!this.streamUrl().trim(),
  );

  browserFeedIdForInline = computed(() => {
    if (!this.isBrowserProtocol()) return '';
    return parseBrowserFeedId(this.streamUrl()) ?? '';
  });

  browserPreviewKinds = computed(() => [MediaStreamKind.BrowserWebcamIngest]);

  previewSessionId = signal<string | null>(null);
  previewHasFrame = signal(false);
  previewStarting = signal(false);
  previewError = signal<string | null>(null);

  previewRunning = computed(() => this.previewSessionId() !== null);

  startDisabled = computed(
    () =>
      this.isBrowserProtocol() ||
      this.useDirectHtml5() ||
      this.previewRunning() ||
      !this.streamUrl().trim(),
  );

  constructor() {
    afterNextRender(() => {
      if (!this.autoStartPreview()) return;
      if (this.isBrowserProtocol() || !this.streamUrl().trim()) return;
      if (this.useDirectHtml5()) return;
      queueMicrotask(() => {
        if (!this.previewRunning()) {
          this.togglePreview();
        }
      });
    });
  }

  onEmbedViewportTap(ev: Event): void {
    if (!this.embedIdleTapEnabled()) return;
    ev.stopPropagation();
    this.togglePreview();
  }

  onDirectHtml5Error(_ev: Event): void {
    if (this.embedInCard()) return;
    this.toastr.warning(
      this.translate.instant('CAMERAS.PREVIEW.BROWSER_PLAY_ERROR'),
      this.translate.instant('CAMERAS.PREVIEW_TITLE', { name: '' }).replace(' — ', ''),
    );
  }

  ngOnDestroy(): void {
    this.stop();
  }

  stop(): void {
    this.browserPush()?.stop();
    this.stopPreviewAndWs(true);
  }

  /** จับเฟรมจาก canvas (worker / browser ingest) หรือ `<video>` (http direct) เป็น JPEG */
  async capturePreviewFrame(): Promise<Blob | null> {
    const browserPush = this.browserPush();
    if (browserPush) {
      const fromBrowser = await browserPush.captureFrame();
      if (fromBrowser) return fromBrowser;
    }
    const player = this.capturePlayer();
    if (!player) return null;
    const canvas = player.nativeCanvas();
    if (canvas && canvas.width > 0 && canvas.height > 0) {
      return new Promise((resolve) => canvas.toBlob((b) => resolve(b), 'image/jpeg', 0.88));
    }
    const video = player.nativeVideo();
    if (video && video.videoWidth > 0 && video.videoHeight > 0) {
      const scratch = document.createElement('canvas');
      scratch.width = video.videoWidth;
      scratch.height = video.videoHeight;
      scratch.getContext('2d')?.drawImage(video, 0, 0);
      return new Promise((resolve) => scratch.toBlob((b) => resolve(b), 'image/jpeg', 0.88));
    }
    return null;
  }

  togglePreview(): void {
    if (this.previewRunning()) {
      this.stopPreviewAndWs(true);
      return;
    }
    if (this.previewStarting()) {
      return;
    }
    if (this.isBrowserProtocol()) {
      return;
    }
    const su = this.streamUrl().trim();
    if (!su) {
      this.toastr.warning(this.translate.instant('CAMERAS.PREVIEW.ENTER_STREAM_URL_FIRST'));
      return;
    }
    this.previewHasFrame.set(false);
    this.previewError.set(null);
    this.previewStarting.set(true);
    // #region agent log
    fetch('http://127.0.0.1:7796/ingest/123b31d4-061c-4d52-8de2-7a876a0e08c3',{method:'POST',headers:{'Content-Type':'application/json','X-Debug-Session-Id':'f34158'},body:JSON.stringify({sessionId:'f34158',location:'camera-stream-preview.component.ts:togglePreview',message:'startPreview called',data:{protocol:this.protocol(),useDirectHtml5:this.useDirectHtml5(),embedInCard:this.embedInCard(),streamUrlLen:su.length,companyId:this.companyId()??null},timestamp:Date.now(),hypothesisId:'E',runId:'pre-fix'})}).catch(()=>{});
    // #endregion
    this.cameraService.startPreview({ stream_url: su, protocol: this.protocol() }, this.companyId()).subscribe({
      next: (res: { preview_session_id: string }) => {
        // #region agent log
        fetch('http://127.0.0.1:7796/ingest/123b31d4-061c-4d52-8de2-7a876a0e08c3',{method:'POST',headers:{'Content-Type':'application/json','X-Debug-Session-Id':'f34158'},body:JSON.stringify({sessionId:'f34158',location:'camera-stream-preview.component.ts:startPreview.next',message:'preview session created',data:{sessionId:res.preview_session_id},timestamp:Date.now(),hypothesisId:'A',runId:'pre-fix'})}).catch(()=>{});
        // #endregion
        this.previewStarting.set(false);
        this.previewSessionId.set(res.preview_session_id);
        this.startPreviewStatusPoll(res.preview_session_id);
      },
      error: (err: { error?: { detail?: string } }) => {
        // #region agent log
        fetch('http://127.0.0.1:7796/ingest/123b31d4-061c-4d52-8de2-7a876a0e08c3',{method:'POST',headers:{'Content-Type':'application/json','X-Debug-Session-Id':'f34158'},body:JSON.stringify({sessionId:'f34158',location:'camera-stream-preview.component.ts:startPreview.error',message:'startPreview API failed',data:{detail:err.error?.detail??null},timestamp:Date.now(),hypothesisId:'A',runId:'pre-fix'})}).catch(()=>{});
        // #endregion
        this.previewStarting.set(false);
        this.previewSessionId.set(null);
        this.previewHasFrame.set(false);
        const msg = err.error?.detail || this.translate.instant('CAMERAS.PREVIEW.START_SESSION_ERROR');
        this.previewError.set(msg);
        this.toastr.error(msg);
      },
    });
  }

  onPreviewFirstFrame(): void {
    // #region agent log
    fetch('http://127.0.0.1:7796/ingest/123b31d4-061c-4d52-8de2-7a876a0e08c3',{method:'POST',headers:{'Content-Type':'application/json','X-Debug-Session-Id':'f34158'},body:JSON.stringify({sessionId:'f34158',location:'camera-stream-preview.component.ts:onPreviewFirstFrame',message:'first frame received',data:{sessionId:this.previewSessionId()},timestamp:Date.now(),hypothesisId:'B',runId:'pre-fix'})}).catch(()=>{});
    // #endregion
    this.stopPreviewStatusPoll();
    this.previewError.set(null);
    if (!this.embedInCard()) {
      this.toastr.success(this.translate.instant('CAMERAS.PREVIEW.CONNECTION_SUCCESS'));
    }
    this.previewHasFrame.set(true);
  }

  onPreviewStreamTimeout(): void {
    // #region agent log
    fetch('http://127.0.0.1:7796/ingest/123b31d4-061c-4d52-8de2-7a876a0e08c3',{method:'POST',headers:{'Content-Type':'application/json','X-Debug-Session-Id':'f34158'},body:JSON.stringify({sessionId:'f34158',location:'camera-stream-preview.component.ts:onPreviewStreamTimeout',message:'30s stream timeout',data:{sessionId:this.previewSessionId(),previewHasFrame:this.previewHasFrame()},timestamp:Date.now(),hypothesisId:'B',runId:'pre-fix'})}).catch(()=>{});
    // #endregion
    const msg = this.translate.instant('CAMERAS.PREVIEW.NO_FRAME_ERROR');
    this.previewError.set(msg);
    if (!this.embedInCard()) {
      this.toastr.warning(
        msg,
        this.translate.instant('CAMERAS.PREVIEW_TITLE', { name: '' }).replace(' — ', ''),
      );
    }
    this.stopPreviewAndWs(true);
  }

  onPreviewStreamError(): void {
    // #region agent log
    fetch('http://127.0.0.1:7796/ingest/123b31d4-061c-4d52-8de2-7a876a0e08c3',{method:'POST',headers:{'Content-Type':'application/json','X-Debug-Session-Id':'f34158'},body:JSON.stringify({sessionId:'f34158',location:'camera-stream-preview.component.ts:onPreviewStreamError',message:'websocket stream error',data:{sessionId:this.previewSessionId()},timestamp:Date.now(),hypothesisId:'C',runId:'pre-fix'})}).catch(()=>{});
    // #endregion
    const msg = this.translate.instant('CAMERAS.PREVIEW.WEBSOCKET_ERROR');
    this.previewError.set(msg);
    if (!this.embedInCard()) {
      this.toastr.error(msg);
    }
    this.stopPreviewAndWs(true);
  }

  private stopPreviewAndWs(callStopApi: boolean): void {
    this.stopPreviewStatusPoll();
    const sid = this.previewSessionId();
    this.previewSessionId.set(null);
    this.previewHasFrame.set(false);
    this.previewStarting.set(false);
    if (callStopApi && sid) {
      this.cameraService.stopPreview(sid, this.companyId()).subscribe({ error: () => {} });
    }
  }

  private startPreviewStatusPoll(sessionId: string): void {
    const gen = ++this.previewStatusPollGen;
    interval(2000)
      .pipe(
        filter(() => gen === this.previewStatusPollGen),
        filter(() => !this.previewHasFrame() && this.previewSessionId() === sessionId),
        switchMap(() => this.cameraService.getPreviewStatus(sessionId, this.companyId())),
        filter((status: { status: string }) => status.status === 'error'),
        take(1),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: () => {
          if (this.previewHasFrame() || this.previewSessionId() !== sessionId) {
            return;
          }
          // #region agent log
          fetch('http://127.0.0.1:7796/ingest/123b31d4-061c-4d52-8de2-7a876a0e08c3',{method:'POST',headers:{'Content-Type':'application/json','X-Debug-Session-Id':'f34158'},body:JSON.stringify({sessionId:'f34158',location:'camera-stream-preview.component.ts:previewStatusPoll',message:'worker reported stream open error',data:{sessionId},timestamp:Date.now(),hypothesisId:'B',runId:'post-fix'})}).catch(()=>{});
          // #endregion
          this.applyPreviewStreamOpenError();
        },
        error: () => {},
      });
  }

  private stopPreviewStatusPoll(): void {
    this.previewStatusPollGen += 1;
  }

  private applyPreviewStreamOpenError(): void {
    const msg = this.translate.instant('CAMERAS.PREVIEW.STREAM_OPEN_FAILED');
    this.previewError.set(msg);
    if (!this.embedInCard()) {
      this.toastr.warning(
        msg,
        this.translate.instant('CAMERAS.PREVIEW_TITLE', { name: '' }).replace(' — ', ''),
      );
    }
    this.stopPreviewAndWs(true);
  }
}
