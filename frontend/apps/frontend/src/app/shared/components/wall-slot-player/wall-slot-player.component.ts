import {
  Component,
  computed,
  ElementRef,
  inject,
  input,
  output,
  viewChild,
} from '@angular/core';
import { MediaStreamKind } from '@app/core/models/media-stream-kind';
import { PipelineResponse } from '@app/core/models';
import { parseBrowserFeedId } from '@app/core/utils/browser-feed';
import {
  pipelineBboxOverlayEnabled,
  webrtcOverlayDelayMs,
} from '@app/core/utils/pipeline-bbox-overlay';
import { pipelineSupportsWebRtcView } from '@app/core/utils/pipeline-webrtc-view';
import { buildPipelineWhepUrl } from '@app/core/utils/whep-url';
import { SystemFeaturesService } from '@app/core/services/system-features.service';
import { MediaPlayerComponent } from '@app/shared/components/media-player/media-player.component';
import { InlineBrowserWebcamPushComponent } from '@app/shared/components/inline-browser-webcam-push/inline-browser-webcam-push.component';

/**
 * ช่องวิดีโอวอลล์หนึ่งช่อง — สตรีม WS เหมือนหน้า Live;
 * ถ้าเป็นกล้อง browser ฝังส่งเว็บแคมในที่เดียวกัน (ไม่ต้องไปหน้า /cameras/ingest/)
 */
@Component({
  selector: 'app-wall-slot-player',
  standalone: true,
  imports: [MediaPlayerComponent, InlineBrowserWebcamPushComponent],
  template: `
    <app-media-player
      [variant]="streamMode() === 'webrtc' ? 'webrtc' : 'ws_canvas'"
      [webrtcUrl]="webrtcUrl()"
      [webrtcOverlayDelayMs]="webrtcOverlayDelayMs()"
      [kinds]="slotKinds()"
      [showKindBadge]="false"
      [shellClass]="'absolute inset-0 w-full h-full flex flex-col min-h-0'"
      [hostBg]="'var(--media-viewport-bg)'"
      [wsType]="'pipeline'"
      [wsConnectionId]="pipelineId()"
      [wsOverlayEnabled]="showBboxOverlay()"
      [wsStreamTimeoutMs]="streamTimeoutMs()"
      [wsSurfaceClass]="'relative w-full flex-1 min-h-0 flex items-center justify-center overflow-hidden'"
      [wsCanvasClass]="'w-full h-full min-h-0 object-cover select-none'"
      (streamTimedOut)="streamTimedOut.emit()"
    >
      @if (browserFeedId()) {
        <div media-player-browser-ingest class="hidden" aria-hidden="true">
          <canvas
            #ingestEncodeCanvas
            class="fixed w-px h-px opacity-0 pointer-events-none -z-10 overflow-hidden"
            aria-hidden="true"
          ></canvas>
          <app-inline-browser-webcam-push
            [feedId]="browserFeedId()!"
            [targetFps]="browserIngestTargetFps()"
            [autoStart]="true"
            [compact]="true"
            [chromeless]="true"
            [drawTarget]="ingestEncodeCanvasEl()"
          />
        </div>
      }
    </app-media-player>
  `,
})
export class WallSlotPlayerComponent {
  private systemFeatures = inject(SystemFeaturesService);

  /** รหัส pipeline ของช่องนี้ */
  pipelineId = input.required<string>();
  /** แถวจากรายการ pipelines (อาจ undefined ช่วงโหลดรายการครั้งแรก) */
  pipeline = input<PipelineResponse | undefined>();

  streamTimedOut = output<void>();

  private ingestCanvas = viewChild<ElementRef<HTMLCanvasElement>>('ingestEncodeCanvas');

  ingestEncodeCanvasEl(): HTMLCanvasElement | null {
    return this.ingestCanvas()?.nativeElement ?? null;
  }

  browserFeedId = computed(() => {
    const p = this.pipeline();
    if (!p) return '';
    const fid = parseBrowserFeedId(p.camera_stream_url);
    if (!fid) return '';
    const proto = (p.camera_protocol ?? '').toLowerCase();
    if (proto === 'browser' || (p.camera_stream_url ?? '').toLowerCase().trim().startsWith('browser://')) {
      return fid;
    }
    return '';
  });

  browserIngestTargetFps = computed(() => {
    const raw = this.pipeline()?.ai_config?.['target_fps'];
    const n = typeof raw === 'number' ? raw : Number(raw);
    if (!Number.isFinite(n) || n <= 0) return 15;
    return Math.max(5, Math.min(30, Math.round(n)));
  });

  /** ยังไม่รู้ metadata ช่อง — ไม่ timeout; browser — ไม่ timeout; อื่น — 30s */
  streamTimeoutMs = computed((): number | null => {
    const p = this.pipeline();
    if (!p) return null;
    return this.browserFeedId() ? null : 30000;
  });

  slotKinds = computed(() => {
    const kinds = [
      this.streamMode() === 'webrtc'
        ? MediaStreamKind.WebRTC
        : MediaStreamKind.VideoWallSlot
    ];
    if (this.browserFeedId()) {
      kinds.push(MediaStreamKind.BrowserWebcamIngest);
    }
    return kinds;
  });

  streamMode = computed<'websocket' | 'webrtc'>(() => {
    const p = this.pipeline();
    if (!p) return 'websocket';
    if (pipelineSupportsWebRtcView(p, this.systemFeatures.mediamtxPublish())) {
      return 'webrtc';
    }
    return 'websocket';
  });

  webrtcUrl = computed(() => {
    const pid = this.pipelineId();
    if (!pid || this.streamMode() !== 'webrtc') {
      return '';
    }
    return buildPipelineWhepUrl(pid);
  });

  showBboxOverlay = computed(() =>
    pipelineBboxOverlayEnabled(
      this.pipeline(),
      this.systemFeatures.clientBboxOverlay(),
      this.streamMode()
    ),
  );

  /** Overlay meta delay to compensate for WebRTC video latency (per-pipeline overridable). */
  webrtcOverlayDelayMs = computed(() => webrtcOverlayDelayMs(this.pipeline()));
}
