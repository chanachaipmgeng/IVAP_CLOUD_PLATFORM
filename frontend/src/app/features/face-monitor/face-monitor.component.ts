import { DatePipe, DOCUMENT } from '@angular/common';
import { Component, DestroyRef, ElementRef, OnDestroy, OnInit, ViewChild, computed, inject, signal, viewChild } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatSelectModule } from '@angular/material/select';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { PipelineResponse } from '../../core/models';
import { MediaStreamKind } from '../../core/models/media-stream-kind';
import { PipelineService } from '../../core/services/pipeline.service';
import { WebSocketService } from '../../core/services/websocket.service';
import { parseBrowserFeedId } from '../../core/utils/browser-feed';
import { MediaPlayerComponent } from '../../shared/components/media-player/media-player.component';
import { InlineBrowserWebcamPushComponent } from '../cameras/inline-browser-webcam-push.component';
import { ToastrService } from 'ngx-toastr';

const FACE_MODEL_TYPES = new Set(['insightface', 'face_recognition', 'face']);

function pipelineSupportsFace(p: PipelineResponse): boolean {
  if (p.model_type && FACE_MODEL_TYPES.has(p.model_type)) {
    return true;
  }
  const models = p.ai_config?.['models'];
  if (Array.isArray(models)) {
    return models.some(
      (m: { model_type?: string }) => m?.model_type && FACE_MODEL_TYPES.has(m.model_type),
    );
  }
  return false;
}

interface FaceEvent {
  id: string;
  name: string;
  confidence: number;
  known: boolean;
  timestamp: Date;
  snapshot_url?: string;
}

@Component({
  selector: 'app-face-monitor',
  standalone: true,
  imports: [
    MatIconModule,
    MatSelectModule,
    MatFormFieldModule,
    MatButtonModule,
    FormsModule,
    DatePipe,
    TranslateModule,
    InlineBrowserWebcamPushComponent,
    MediaPlayerComponent,
  ],
  templateUrl: './face-monitor.component.html',
})
export class FaceMonitorComponent implements OnInit, OnDestroy {
  private pipelineService = inject(PipelineService);
  private wsService = inject(WebSocketService);
  private destroyRef = inject(DestroyRef);
  private translate = inject(TranslateService);
  private toastr = inject(ToastrService);
  private document = inject(DOCUMENT);

  @ViewChild('faceMedia') faceMedia?: MediaPlayerComponent;

  private ingestEncodeCanvasRef = viewChild<ElementRef<HTMLCanvasElement>>('ingestEncodeCanvas');

  isFullscreen = signal(false);
  framesReceived = signal(0);
  lastFrameAt = signal<Date | null>(null);

  hasFaceStreamSignal = computed(() => this.framesReceived() > 0);

  pipelines = signal<PipelineResponse[]>([]);
  facePipelines = computed(() => this.pipelines().filter(pipelineSupportsFace));

  selectedPipeline = '';
  faceEvents = signal<FaceEvent[]>([]);

  /** id ไปป์ไลน์ที่เชื่อม WS ได้ (รองรับใบหน้า) — ว่างถ้าเลือกไม่ถูกต้อง */
  faceStreamConnectionId = computed(() => {
    const id = this.selectedPipeline?.trim();
    if (!id) return '';
    const p = this.pipelines().find((x) => x.id === id);
    if (!p || !pipelineSupportsFace(p)) return '';
    return id;
  });

  faceStreamKinds = computed(() => {
    const kinds = [MediaStreamKind.PipelineWebSocket];
    if (this.browserIngestFeedId()) {
      kinds.push(MediaStreamKind.BrowserWebcamIngest);
    }
    return kinds;
  });

  /** แสดง overlay สด / สถิติ — มี WS หรือมี browser ingest */
  faceShowOverlays = computed(() => !!this.faceStreamConnectionId() || !!this.browserIngestFeedId());

  /** จำนวน known ที่ detect ได้รวมทั้งหมด */
  totalKnown = computed(() => this.faceEvents().filter((e) => e.known).length);
  /** จำนวน unknown ที่ detect ได้รวมทั้งหมด */
  totalUnknown = computed(() => this.faceEvents().filter((e) => !e.known).length);

  private eventCounter = 0;

  private readonly onFullscreenChange = (): void => {
    this.isFullscreen.set(!!this.document.fullscreenElement);
  };

  ngOnInit(): void {
    this.document.addEventListener('fullscreenchange', this.onFullscreenChange);
    this.loadPipelines();
    this.listenForFaceEvents();
  }

  ngOnDestroy(): void {
    this.document.removeEventListener('fullscreenchange', this.onFullscreenChange);
  }

  onStreamFrames(n: number): void {
    this.framesReceived.set(n);
    if (n > 0) {
      this.lastFrameAt.set(new Date());
    }
  }

  onFacePipelineSelection(value: string): void {
    this.selectedPipeline = value;
    this.framesReceived.set(0);
    this.lastFrameAt.set(null);
  }

  ingestEncodeCanvasEl(): HTMLCanvasElement | null {
    return this.ingestEncodeCanvasRef()?.nativeElement ?? null;
  }

  toggleFullscreen(): void {
    this.faceMedia?.toggleFullscreen();
  }

  captureScreenshot(): void {
    const canvas = this.faceMedia?.nativeCanvas();
    if (!canvas || canvas.width === 0) return;
    const dataUrl = canvas.toDataURL('image/png');
    const link = this.document.createElement('a');
    const id = this.selectedPipeline?.trim().slice(0, 8) || 'face';
    link.href = dataUrl;
    link.download = `face_monitor_${id}_${Date.now()}.png`;
    link.click();
  }

  /** ไปป์ไลน์ที่เลือกเป็นกล้อง browser — worker รับเฟรมจากหน้า ingest เท่านั้น */
  browserIngestFeedId(): string | null {
    const id = this.selectedPipeline;
    if (!id) return null;
    const p = this.pipelines().find((x) => x.id === id);
    if (!p) return null;
    if ((p.camera_protocol ?? '').toLowerCase() !== 'browser') return null;
    return parseBrowserFeedId(p.camera_stream_url);
  }

  /** โปรโตคอล browser แต่ไม่มี ``browser://`` ใน stream_url */
  browserPipelineMissingFeed(): boolean {
    const id = this.selectedPipeline;
    if (!id) return false;
    const p = this.pipelines().find((x) => x.id === id);
    if (!p) return false;
    if ((p.camera_protocol ?? '').toLowerCase() !== 'browser') return false;
    return parseBrowserFeedId(p.camera_stream_url) === null;
  }

  /** แสดง canvas เมื่อมี connection หรือเป็น pipeline browser */
  showStreamCanvas(): boolean {
    return !!this.faceStreamConnectionId() || !!this.browserIngestFeedId();
  }

  pipelineLabel(p: PipelineResponse): string {
    const t = p.model_type ?? this.translate.instant('FACE_MONITOR.PIPELINE_FALLBACK');
    if (p.camera_name && p.model_name) {
      return `${p.camera_name} → ${p.model_name} (${t})`;
    }
    const short = p.id.substring(0, 8);
    return `${t} · ${short}`;
  }

  clearEvents(): void {
    this.faceEvents.set([]);
  }

  private loadPipelines(): void {
    this.pipelineService.list().subscribe({
      next: (data: PipelineResponse[]) => {
        const list = Array.isArray(data) ? data : ((data as unknown as { items?: PipelineResponse[] }).items ?? []);
        this.pipelines.set(list);
        const face = list.filter(pipelineSupportsFace);
        if (face.length && !this.selectedPipeline) {
          this.selectedPipeline = face[0].id;
        }
      },
      error: (err) => {
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
      }
    });
  }

  private listenForFaceEvents(): void {
    this.wsService
      .connectEvents()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (data: Record<string, unknown>) => {
          if (data['event_type'] !== 'face_recognition') return;

          const payload = (data['payload'] as Record<string, unknown>) || {};
          const detections = (payload['detections'] as any[]) || [];

          const pipelineId = data['pipeline_id'] as string;
          if (this.selectedPipeline && pipelineId && pipelineId !== this.selectedPipeline) return;

          for (const det of detections) {
            if (!det.label?.startsWith('face')) continue;
            const known = !!det.matched_user;
            const name =
              det.matched_user ||
              (det.label === 'face:Unknown' ? 'Unknown' : det.label?.replace('face:', '') || 'Unknown');
            const evt: FaceEvent = {
              id: `fe-${++this.eventCounter}`,
              name,
              confidence: det.confidence ?? det.similarity ?? 0,
              known,
              timestamp: new Date(),
              snapshot_url: data['snapshot_url'] as string,
            };
            this.faceEvents.update((list) => [evt, ...list].slice(0, 100));
          }
        },
      });
  }
}
