import {
  Component,
  computed,
  DestroyRef,
  ElementRef,
  OnDestroy,
  OnInit,
  ViewChild,
  inject,
  signal,
  viewChild,
  isDevMode,
} from '@angular/core';
import { DOCUMENT, UpperCasePipe, DatePipe } from '@angular/common';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { Subject, Subscription, bufferTime, filter } from 'rxjs';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { WebSocketService } from '@app/core/services/websocket.service';
import { PipelineService } from '@app/core/services/pipeline.service';
import { SystemFeaturesService } from '@app/core/services/system-features.service';
import { PipelineResponse } from '@app/core/models';
import { MatSnackBar } from '@angular/material/snack-bar';
import { MediaStreamKind } from '@app/core/models/media-stream-kind';
import { parseBrowserFeedId } from '@app/core/utils/browser-feed';
import {
  pipelineBboxOverlayEnabled,
  webrtcOverlayDelayMs,
} from '@app/core/utils/pipeline-bbox-overlay';
import { pipelineSupportsWebRtcView } from '@app/core/utils/pipeline-webrtc-view';
import { buildPipelineWhepUrl } from '@app/core/utils/whep-url';
import { MediaPlayerComponent } from '@app/shared/components/media-player/media-player.component';
import { InlineBrowserWebcamPushComponent } from '@app/shared/components/inline-browser-webcam-push/inline-browser-webcam-push.component';
import { APP_M3_SNACKBAR_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';

@Component({
  selector: 'app-live-stream',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    UpperCasePipe,
    DatePipe,
    RouterLink,
    TranslateModule,
    MatButtonModule,
    MatIconModule,
    InlineBrowserWebcamPushComponent,
    MediaPlayerComponent,
  ],
  templateUrl: './live-stream.component.html',
})
export class LiveStreamComponent implements OnInit, OnDestroy {
  @ViewChild('videoContainer') videoContainer?: MediaPlayerComponent;

  constructor() {
    const id = this.route.snapshot.paramMap.get('pipelineId');
    if (id) {
      this.pipelineId.set(id);
    }
  }

  private ingestEncodeCanvasRef = viewChild<ElementRef<HTMLCanvasElement>>('ingestEncodeCanvas');

  /** canvas ซ่อนสำหรับ browser ingest — ไม่ใช้ canvas สตรีมสด (จะได้ไม่ซ้อนสองวิดีโอ) */
  ingestEncodeCanvasEl(): HTMLCanvasElement | null {
    return this.ingestEncodeCanvasRef()?.nativeElement ?? null;
  }

  private document = inject(DOCUMENT);

  /** ใช้ใน constructor สำหรับ pipelineId จาก URL ก่อน CD แรก — ให้ WS สตรีมต่อทันที */
  private route = inject(ActivatedRoute);
  private destroyRef = inject(DestroyRef);
  private wsService = inject(WebSocketService);
  private pipelineService = inject(PipelineService);
  private systemFeatures = inject(SystemFeaturesService);
  private snackBar = inject(MatSnackBar);
  private translate = inject(TranslateService);

  private eventsSub: Subscription | null = null;
  private statusSub: Subscription | null = null;
  private eventSubject = new Subject<Record<string, unknown>>();

  isFullscreen = signal(false);
  /**
   * Default to the always-available WebSocket transport. When
   * ``ENABLE_MEDIAMTX_PUBLISH`` is on (reported by ``/system/features``)
   * we promote the default to WebRTC once that snapshot loads.
   */
  streamMode = signal<'websocket' | 'webrtc'>('websocket');

  /**
   * Overlay renders over the WebSocket canvas only (WebRTC paints its own
   * frames) when the platform feature flag is on. ``bbox_overlay`` is always
   * enabled in ``ai_config``; legacy running pipelines may need one restart.
   */
  showBboxOverlay = computed(() =>
    pipelineBboxOverlayEnabled(
      this.pipeline(),
      this.systemFeatures.clientBboxOverlay(),
      this.streamMode(),
    ),
  );

  /** Browser webcam pipelines must use WebSocket — WebRTC/WHEP is not supported. */
  canUseWebRtcView = computed(() =>
    pipelineSupportsWebRtcView(this.pipeline(), this.systemFeatures.mediamtxPublish()),
  );

  pipelineId = signal('');
  pipeline = signal<PipelineResponse | null>(null);
  pipelineLoadError = signal<string | null>(null);

  /** ฟีด browser สำหรับฝังส่งเว็บแคม — ว่างถ้าไม่ใช่กล้อง browser */
  browserIngestFeedId = computed(() => {
    const p = this.pipeline();
    if (!p || (p.camera_protocol ?? '').toLowerCase() !== 'browser') return '';
    return parseBrowserFeedId(p.camera_stream_url) ?? '';
  });

  browserIngestTargetFps = computed(() => {
    const raw = this.pipeline()?.ai_config?.['target_fps'];
    const n = typeof raw === 'number' ? raw : Number(raw);
    if (!Number.isFinite(n) || n <= 0) return 12;
    return Math.max(5, Math.min(30, Math.round(n)));
  });

  companyPipelines = signal<PipelineResponse[]>([]);

  /** Other running pipelines on the same camera — can cause mixed overlays on Live. */
  siblingRunningPipelines = computed(() => {
    const p = this.pipeline();
    if (!p?.camera_id) return [];
    const pid = this.pipelineId();
    return this.companyPipelines().filter(
      (row) =>
        row.id !== pid &&
        row.camera_id === p.camera_id &&
        row.status === 'running',
    );
  });

  liveStreamKinds = computed(() => {
    const kinds = [
      this.streamMode() === 'webrtc'
        ? MediaStreamKind.WebRTC
        : MediaStreamKind.PipelineWebSocket,
    ];
    // Browser ingest strip explains webcam → worker; avoid duplicate badge labels on top.
    return kinds;
  });

  webrtcUrl = computed(() => {
    const pid = this.pipelineId();
    if (!pid || this.streamMode() !== 'webrtc') {
      return '';
    }
    return buildPipelineWhepUrl(pid);
  });

  /** Overlay meta delay to compensate for WebRTC video latency (per-pipeline overridable). */
  webrtcOverlayDelayMs = computed(() => webrtcOverlayDelayMs(this.pipeline()));

  framesReceived = signal(0);
  lastFrameAt = signal<Date | null>(null);
  streamPending = signal(false);
  /** Browser-ingest pipeline idle: worker is running but no getUserMedia frames. */
  feedWaiting = signal(false);
  detectionEvents = signal<{ event_type: string; confidence: number | null; timestamp: Date }[]>([]);
  totalDetections = signal(0);

  /** Ticks every second so `streamStale` can compare against wall-clock time. */
  private readonly nowTick = signal(Date.now());
  private staleTimer: ReturnType<typeof setInterval> | null = null;
  /** No frame for this long while "running" ⇒ treat the stream as stalled. */
  private static readonly STREAM_STALE_MS = 5000;

  /** True when the pipeline is running but frames stopped arriving — the player
   *  is showing a frozen frame while the socket silently reconnects. Drives a
   *  "reconnecting…" overlay instead of a misleading live/REC indicator. */
  readonly streamStale = computed(() => {
    if (this.pipeline()?.status !== 'running') return false;
    const last = this.lastFrameAt();
    if (!last) return false; // first frame not received yet → handled by streamPending
    return this.nowTick() - last.getTime() > LiveStreamComponent.STREAM_STALE_MS;
  });

  ngOnInit(): void {
    this.document.addEventListener('fullscreenchange', () => {
      this.isFullscreen.set(!!this.document.fullscreenElement);
    });

    this.systemFeatures.refresh().subscribe(() => {
      this.applyStreamModeForPipeline(this.pipeline());
    });

    this.eventSubject
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        bufferTime(500),
        filter((events) => events.length > 0)
      )
      .subscribe((events) => {
        let count = 0;
        const newEvents: { event_type: string; confidence: number | null; timestamp: Date }[] = [];
        for (const event of events) {
          count++;
          const conf = event['confidence'];
          const c = typeof conf === 'number' ? conf : conf != null && !Number.isNaN(Number(conf)) ? Number(conf) : null;
          newEvents.push({
            event_type: (event['event_type'] as string) || 'event',
            confidence: c,
            timestamp: new Date(),
          });
        }
        this.totalDetections.update((v) => v + count);
        this.detectionEvents.update((old) => {
          const updated = [...newEvents.reverse(), ...old];
          return updated.length > 12 ? updated.slice(0, 12) : updated;
        });
      });

    this.route.paramMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((pm) => {
      const id = pm.get('pipelineId');
      if (!id) return;
      this.pipelineId.set(id);
      this.framesReceived.set(0);
      this.lastFrameAt.set(null);
      this.streamPending.set(true);
      this.loadPipeline();
      setTimeout(() => {
        this.connectEventsStream();
      }, 50);
    });

    // Drive the stream-staleness clock (cheap 1 Hz tick; the computed only reacts
    // while a running pipeline has gone quiet).
    this.staleTimer = setInterval(() => this.nowTick.set(Date.now()), 1000);
  }

  onStreamFrames(n: number): void {
    this.framesReceived.set(n);
    this.streamPending.set(n === 0);
    if (n > 0) {
      this.lastFrameAt.set(new Date());
      this.feedWaiting.set(false);
    }
  }

  onWebrtcError(err: string): void {
    if (isDevMode()) console.error('WebRTC failed, falling back to WebSocket:', err);
    if (this.streamMode() === 'webrtc') {
      this.streamMode.set('websocket');
      this.snackBar.open(this.translate.instant('LIVE_VIEW.WEBRTC_FALLBACK'), this.translate.instant('COMMON.CLOSE'), { duration: 3000, ...APP_M3_SNACKBAR_DEFAULTS });
    }
  }

  private connectEventsStream(): void {
    this.eventsSub?.unsubscribe();
    this.statusSub?.unsubscribe();
    this.eventsSub = this.wsService
      .connectEvents(this.pipelineId())
      .subscribe({
        next: (event: Record<string, unknown>) => {
          const evtType = event['event_type'] as string;
          if (evtType === 'PIPELINE_STARTING') {
            this.pipeline.update(p => p ? {...p, status: 'starting'} : p);
            this.streamPending.set(true);
            this.refreshSiblingPipelines();
            return;
          }
          if (evtType === 'PIPELINE_STARTED' || evtType === 'PIPELINE_RUNNING') {
            this.pipeline.update(p => p ? {...p, status: 'running'} : p);
            this.refreshSiblingPipelines();
            return;
          }
          if (evtType === 'PIPELINE_STOPPING') {
            this.pipeline.update(p => p ? {...p, status: 'stopping'} : p);
            return;
          }
          if (evtType === 'PIPELINE_STOPPED') {
            this.pipeline.update(p => p ? {...p, status: 'stopped'} : p);
            this.framesReceived.set(0);
            this.streamPending.set(false);
            this.feedWaiting.set(false);
            this.refreshSiblingPipelines();
            return;
          }
          if (evtType === 'PIPELINE_ERROR' || evtType === 'PIPELINE_CRASHED') {
            this.pipeline.update(p => p ? {...p, status: 'error'} : p);
            this.framesReceived.set(0);
            this.streamPending.set(false);
            this.feedWaiting.set(false);
            return;
          }
          this.eventSubject.next(event);
        },
      });
    this.statusSub = this.wsService.connectPipelineStatus().subscribe({
      next: (msg) => {
        if (String(msg['pipeline_id'] ?? '') !== this.pipelineId()) return;
        if (msg['event_type'] !== 'PIPELINE_FEED_STATUS') return;
        const payload = (msg['payload'] ?? {}) as Record<string, unknown>;
        const feed =
          String(payload['feed_status'] ?? msg['status'] ?? '').trim().toLowerCase();
        this.feedWaiting.set(feed === 'waiting_for_feed');
      },
    });
  }

  private loadPipeline(): void {
    this.pipeline.set(null);
    this.pipelineLoadError.set(null);
    this.pipelineService.getById(this.pipelineId()).subscribe({
      next: (p) => {
        this.pipeline.set(p);
        this.applyStreamModeForPipeline(p);
        this.refreshSiblingPipelines();
      },
      error: (err) =>
        this.pipelineLoadError.set(err.error?.detail || err.message || this.translate.instant('TOAST.PIPELINE_LOAD_FAIL')),
    });
  }

  private refreshSiblingPipelines(): void {
    this.pipelineService.list().subscribe({
      next: (items) => this.companyPipelines.set(items),
      error: () => this.companyPipelines.set([]),
    });
  }

  /** Keep browser-camera pipelines on WebSocket; optionally promote RTSP pipelines to WebRTC. */
  private applyStreamModeForPipeline(p: PipelineResponse | null): void {
    if (!p) {
      return;
    }
    if (!pipelineSupportsWebRtcView(p, this.systemFeatures.mediamtxPublish())) {
      if (this.streamMode() === 'webrtc') {
        this.streamMode.set('websocket');
        this.streamPending.set(true);
      }
      return;
    }
    if (this.systemFeatures.mediamtxPublish() && this.streamMode() === 'websocket') {
      this.streamMode.set('webrtc');
      this.streamPending.set(false);
    }
  }

  hasLiveSignal(): boolean {
    return this.framesReceived() > 0;
  }

  captureScreenshot(): void {
    const canvas = this.videoContainer?.nativeCanvas();
    if (!canvas || canvas.width === 0) return;

    const dataUrl = canvas.toDataURL('image/png');

    const link = document.createElement('a');
    link.href = dataUrl;
    link.download = `screenshot_${this.pipelineId().slice(0, 8)}_${Date.now()}.png`;
    link.click();
  }

  toggleFullscreen(): void {
    this.videoContainer?.toggleFullscreen();
  }

  toggleStreamMode(): void {
    if (this.streamMode() === 'websocket') {
      if (!this.canUseWebRtcView()) {
        this.snackBar.open(
          this.translate.instant('LIVE_VIEW.WEBRTC_BROWSER_UNSUPPORTED'),
          this.translate.instant('COMMON.CLOSE'),
          { duration: 5000, ...APP_M3_SNACKBAR_DEFAULTS },
        );
        return;
      }
      this.streamMode.set('webrtc');
      this.streamPending.set(false);
    } else {
      this.streamMode.set('websocket');
      this.streamPending.set(true);
    }
    this.framesReceived.set(0);
  }

  togglePipelineStatus(): void {
    const p = this.pipeline();
    if (!p) return;
    
    if (p.status === 'running' || p.status === 'starting') {
      this.pipelineService.stop(p.id).subscribe({
        next: (res) => {
           this.pipeline.set(res);
           this.refreshSiblingPipelines();
           this.snackBar.open(this.translate.instant('TOAST.PIPELINE_STOP_SENT'), this.translate.instant('COMMON.CLOSE'), { duration: 3000, ...APP_M3_SNACKBAR_DEFAULTS });
        },
        error: (err) => this.snackBar.open(err.error?.detail || this.translate.instant('TOAST.PIPELINE_STOP_SEND_FAIL'), this.translate.instant('COMMON.CLOSE'), { duration: 3000, ...APP_M3_SNACKBAR_DEFAULTS })
      });
    } else if (p.status !== 'stopping') {
      this.pipelineService.start(p.id).subscribe({
        next: (res) => {
           this.pipeline.set(res);
           this.framesReceived.set(0);
           this.streamPending.set(true);
           this.refreshSiblingPipelines();
           this.snackBar.open(this.translate.instant('TOAST.PIPELINE_START_SENT'), this.translate.instant('COMMON.CLOSE'), { duration: 3000, ...APP_M3_SNACKBAR_DEFAULTS });
        },
        error: (err) => this.snackBar.open(err.error?.detail || this.translate.instant('TOAST.PIPELINE_START_SEND_FAIL'), this.translate.instant('COMMON.CLOSE'), { duration: 3000, ...APP_M3_SNACKBAR_DEFAULTS })
      });
    }
  }

  /** Stop then start so the worker reloads ``ai_config.bbox_overlay`` (clean stream + metadata). */
  restartPipelineForOverlay(): void {
    const p = this.pipeline();
    if (!p) return;
    this.pipelineService.stop(p.id).subscribe({
      next: (stopped) => {
        this.pipeline.set(stopped);
        this.pipelineService.start(p.id).subscribe({
          next: (res) => {
            this.pipeline.set(res);
            this.framesReceived.set(0);
            this.streamPending.set(true);
            this.snackBar.open(
              this.translate.instant('LIVE_VIEW.OVERLAY_RESTART_SENT'),
              this.translate.instant('COMMON.CLOSE'),
              { duration: 4000, ...APP_M3_SNACKBAR_DEFAULTS },
            );
          },
          error: (err) =>
            this.snackBar.open(
              err.error?.detail || this.translate.instant('TOAST.PIPELINE_START_SEND_FAIL'),
              this.translate.instant('COMMON.CLOSE'),
              { duration: 4000, ...APP_M3_SNACKBAR_DEFAULTS },
            ),
        });
      },
      error: (err) =>
        this.snackBar.open(
          err.error?.detail || this.translate.instant('TOAST.PIPELINE_STOP_SEND_FAIL'),
          this.translate.instant('COMMON.CLOSE'),
          { duration: 4000, ...APP_M3_SNACKBAR_DEFAULTS },
        ),
    });
  }

  ngOnDestroy(): void {
    this.eventsSub?.unsubscribe();
    this.statusSub?.unsubscribe();
    if (this.staleTimer) clearInterval(this.staleTimer);
  }
}
