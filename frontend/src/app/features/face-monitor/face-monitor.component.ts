import { DatePipe } from '@angular/common';
import { Component, DestroyRef, ElementRef, OnInit, ViewChild, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatSelectModule } from '@angular/material/select';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { Subscription } from 'rxjs';
import { RouterLink } from '@angular/router';
import { PipelineResponse } from '../../core/models';
import { PipelineService } from '../../core/services/pipeline.service';
import { WebSocketService } from '../../core/services/websocket.service';
import { parseBrowserFeedId } from '../../core/utils/browser-feed';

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
    RouterLink,
  ],
  templateUrl: './face-monitor.component.html',
})
export class FaceMonitorComponent implements OnInit {
  private pipelineService = inject(PipelineService);
  private wsService = inject(WebSocketService);
  private destroyRef = inject(DestroyRef);
  private translate = inject(TranslateService);

  @ViewChild('streamCanvas') streamCanvas?: ElementRef<HTMLCanvasElement>;

  pipelines = signal<PipelineResponse[]>([]);
  facePipelines = computed(() => this.pipelines().filter(pipelineSupportsFace));

  selectedPipeline = '';
  streaming = signal(false);
  faceEvents = signal<FaceEvent[]>([]);

  /** จำนวน known ที่ detect ได้รวมทั้งหมด */
  totalKnown = computed(() => this.faceEvents().filter((e) => e.known).length);
  /** จำนวน unknown ที่ detect ได้รวมทั้งหมด */
  totalUnknown = computed(() => this.faceEvents().filter((e) => !e.known).length);

  private eventCounter = 0;
  private streamSub?: Subscription;

  ngOnInit(): void {
    this.loadPipelines();
    this.listenForFaceEvents();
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
          this.onPipelineChange();
        }
      },
    });
  }

  onPipelineChange(): void {
    if (!this.selectedPipeline) return;
    this.connectStream();
  }

  private connectStream(): void {
    this.streamSub?.unsubscribe();
    const p = this.pipelines().find((x) => x.id === this.selectedPipeline);
    if (!p || !pipelineSupportsFace(p)) {
      this.streaming.set(false);
      return;
    }
    this.streaming.set(true);

    this.streamSub = this.wsService
      .connectStream(this.selectedPipeline)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (blob: Blob) => {
          const canvas = this.streamCanvas?.nativeElement;
          if (!canvas) return;
          const objectUrl = URL.createObjectURL(blob);
          const img = new Image();
          img.onload = () => {
            const ctx = canvas.getContext('2d');
            if (canvas.width !== img.width) canvas.width = img.width;
            if (canvas.height !== img.height) canvas.height = img.height;
            ctx?.drawImage(img, 0, 0);
            URL.revokeObjectURL(objectUrl);
          };
          img.onerror = () => URL.revokeObjectURL(objectUrl);
          img.src = objectUrl;
        },
        error: () => this.streaming.set(false),
        complete: () => this.streaming.set(false),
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
