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
} from '@angular/core';
import { DOCUMENT, UpperCasePipe, DatePipe } from '@angular/common';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { Subject, Subscription, bufferTime, filter } from 'rxjs';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { WebSocketService } from '../../core/services/websocket.service';
import { PipelineService } from '../../core/services/pipeline.service';
import { SystemFeaturesService } from '../../core/services/system-features.service';
import { PipelineResponse } from '../../core/models';
import { MatSnackBar } from '@angular/material/snack-bar';
import { MediaStreamKind } from '../../core/models/media-stream-kind';
import { parseBrowserFeedId } from '../../core/utils/browser-feed';
import { MediaPlayerComponent } from '../../shared/components/media-player/media-player.component';
import { InlineBrowserWebcamPushComponent } from '../cameras/inline-browser-webcam-push.component';

@Component({
  selector: 'app-live-stream',
  standalone: true,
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
  private eventSubject = new Subject<Record<string, unknown>>();

  isFullscreen = signal(false);
  /**
   * Default to the always-available WebSocket transport. When
   * ``ENABLE_MEDIAMTX_PUBLISH`` is on (reported by ``/system/features``)
   * we promote the default to WebRTC once that snapshot loads.
   */
  streamMode = signal<'websocket' | 'webrtc'>('websocket');

  /** User toggle for the smooth, animated detection bbox overlay. */
  bboxOverlayEnabled = signal(true);
  /**
   * Overlay renders over the WebSocket canvas only (WebRTC paints its own
   * frames) and only when the platform feature flag is on. The pipeline must
   * run in ``ai_config.bbox_overlay`` mode for the worker to emit metadata;
   * otherwise the overlay stays empty.
   */
  showBboxOverlay = computed(
    () =>
      this.bboxOverlayEnabled() &&
      this.streamMode() === 'websocket' &&
      this.systemFeatures.clientBboxOverlay(),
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

  liveStreamKinds = computed(() => {
    const kinds = [
      this.streamMode() === 'webrtc' 
        ? MediaStreamKind.WebRTC 
        : MediaStreamKind.PipelineWebSocket
    ];
    if (this.browserIngestFeedId()) {
      kinds.push(MediaStreamKind.BrowserWebcamIngest);
    }
    return kinds;
  });

  webrtcUrl = computed(() => {
    const pid = this.pipelineId();
    if (!pid) return '';
    // Use the same host but port 8889 for MediaMTX WebRTC (WHEP)
    const host = window.location.hostname;
    return `http://${host}:8889/${pid}/whep`;
  });

  framesReceived = signal(0);
  lastFrameAt = signal<Date | null>(null);
  streamPending = signal(false);
  detectionEvents = signal<{ event_type: string; confidence: number | null; timestamp: Date }[]>([]);
  totalDetections = signal(0);

  ngOnInit(): void {
    this.document.addEventListener('fullscreenchange', () => {
      this.isFullscreen.set(!!this.document.fullscreenElement);
    });

    this.systemFeatures.refresh().subscribe((feat) => {
      // Promote WebRTC only if the operator left the user on the default
      // ('websocket') — never override an explicit toggle.
      if (feat.mediamtx_publish && this.streamMode() === 'websocket') {
        this.streamMode.set('webrtc');
      }
    });

    this.eventSubject
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        bufferTime(500),
        filter((events) => events.length > 0)
      )
      .subscribe((events) => {
        let count = 0;
        const newEvents: any[] = [];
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
  }

  onStreamFrames(n: number): void {
    this.framesReceived.set(n);
    this.streamPending.set(n === 0);
    if (n > 0) {
      this.lastFrameAt.set(new Date());
    }
  }

  onWebrtcError(err: string): void {
    console.error('WebRTC failed, falling back to WebSocket:', err);
    if (this.streamMode() === 'webrtc') {
      this.streamMode.set('websocket');
      this.snackBar.open(this.translate.instant('LIVE_VIEW.WEBRTC_FALLBACK'), this.translate.instant('COMMON.CLOSE'), { duration: 3000 });
    }
  }

  private connectEventsStream(): void {
    this.eventsSub?.unsubscribe();
    this.eventsSub = this.wsService
      .connectEvents(this.pipelineId())
      .subscribe({
        next: (event: Record<string, unknown>) => {
          const evtType = event['event_type'] as string;
          if (evtType === 'PIPELINE_STARTED' || evtType === 'PIPELINE_RUNNING') {
            this.pipeline.update(p => p ? {...p, status: 'running'} : p);
            return;
          }
          if (evtType === 'PIPELINE_STOPPED') {
            this.pipeline.update(p => p ? {...p, status: 'stopped'} : p);
            this.framesReceived.set(0);
            this.streamPending.set(false);
            return;
          }
          if (evtType === 'PIPELINE_ERROR' || evtType === 'PIPELINE_CRASHED') {
            this.pipeline.update(p => p ? {...p, status: 'error'} : p);
            this.framesReceived.set(0);
            this.streamPending.set(false);
            return;
          }
          this.eventSubject.next(event);
        },
      });
  }

  private loadPipeline(): void {
    this.pipeline.set(null);
    this.pipelineLoadError.set(null);
    this.pipelineService.getById(this.pipelineId()).subscribe({
      next: (p) => this.pipeline.set(p),
      error: (err) =>
        this.pipelineLoadError.set(err.error?.detail || err.message || 'Failed to load pipeline'),
    });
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

  toggleBboxOverlay(): void {
    this.bboxOverlayEnabled.update((v) => !v);
  }

  toggleStreamMode(): void {
    this.streamMode.update(m => m === 'websocket' ? 'webrtc' : 'websocket');
    this.framesReceived.set(0);
    if (this.streamMode() === 'websocket') {
       this.streamPending.set(true);
    } else {
       this.streamPending.set(false); // webrtc handles its own loading
    }
  }

  togglePipelineStatus(): void {
    const p = this.pipeline();
    if (!p) return;
    
    if (p.status === 'running') {
      this.pipelineService.stop(p.id).subscribe({
        next: (res) => {
           this.pipeline.set(res);
           this.snackBar.open(this.translate.instant('TOAST.PIPELINE_STOP_SENT'), this.translate.instant('COMMON.CLOSE'), { duration: 3000 });
        },
        error: (err) => this.snackBar.open(err.error?.detail || this.translate.instant('TOAST.PIPELINE_STOP_SEND_FAIL'), this.translate.instant('COMMON.CLOSE'), { duration: 3000 })
      });
    } else {
      this.pipelineService.start(p.id).subscribe({
        next: (res) => {
           this.pipeline.set(res);
           this.framesReceived.set(0);
           this.streamPending.set(true);
           this.snackBar.open(this.translate.instant('TOAST.PIPELINE_START_SENT'), this.translate.instant('COMMON.CLOSE'), { duration: 3000 });
        },
        error: (err) => this.snackBar.open(err.error?.detail || this.translate.instant('TOAST.PIPELINE_START_SEND_FAIL'), this.translate.instant('COMMON.CLOSE'), { duration: 3000 })
      });
    }
  }

  ngOnDestroy(): void {
    this.eventsSub?.unsubscribe();
  }
}
