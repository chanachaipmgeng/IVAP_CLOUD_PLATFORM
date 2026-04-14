import { DatePipe } from '@angular/common';
import { Component, DestroyRef, ElementRef, OnInit, ViewChild, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatSelectModule } from '@angular/material/select';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { Subscription } from 'rxjs';
import { PipelineResponse } from '../../core/models';
import { PipelineService } from '../../core/services/pipeline.service';
import { WebSocketService } from '../../core/services/websocket.service';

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
    FormsModule,
    DatePipe,
    TranslateModule,
  ],
  template: `
    <div class="space-y-4">
      <div class="flex items-center justify-between flex-wrap gap-4">
        <div>
          <h1 class="text-2xl font-bold" style="color: var(--text-primary);">
            {{ 'FACE_MONITOR.TITLE' | translate }}
          </h1>
          <p class="text-sm mt-1" style="color: var(--text-muted);">
            {{ 'FACE_MONITOR.SUBTITLE' | translate }}
          </p>
        </div>
        <mat-form-field appearance="outline" class="!w-72">
          <mat-label>{{ 'FACE_MONITOR.SELECT_PIPELINE' | translate }}</mat-label>
          <mat-select [(value)]="selectedPipeline" (selectionChange)="onPipelineChange()">
            @for (p of facePipelines(); track p.id) {
              <mat-option [value]="p.id">{{ pipelineLabel(p) }}</mat-option>
            }
          </mat-select>
        </mat-form-field>
      </div>

      @if (!facePipelines().length) {
        <div class="rounded-xl cyber-border p-6 text-sm" style="background: var(--bg-card); color: var(--text-muted);">
          <mat-icon class="!align-middle mr-2">info</mat-icon>
          {{ 'FACE_MONITOR.NO_FACE_PIPELINES' | translate }}
        </div>
      }

      <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div class="lg:col-span-2">
          <div class="rounded-xl overflow-hidden cyber-border" style="background: var(--bg-card);">
            <div class="aspect-video bg-black flex items-center justify-center relative">
              @if (streaming()) {
                <canvas #streamCanvas class="w-full h-full object-contain"></canvas>
              } @else {
                <div class="text-center" style="color: var(--text-muted);">
                  <mat-icon class="!text-5xl !w-12 !h-12 mb-2">videocam_off</mat-icon>
                  <p>{{ 'FACE_MONITOR.SELECT_TO_STREAM' | translate }}</p>
                </div>
              }

              @if (streaming()) {
                <div
                  class="absolute top-3 left-3 flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium"
                  style="background: rgba(239,68,68,0.8); color: white;"
                >
                  <span class="w-2 h-2 rounded-full bg-white animate-pulse"></span>
                  {{ 'FACE_MONITOR.LIVE' | translate }}
                </div>
              }
            </div>
          </div>
        </div>

        <div class="lg:col-span-1">
          <div class="rounded-xl cyber-border h-full flex flex-col" style="background: var(--bg-card);">
            <div class="px-4 py-3 border-b border-gray-800 flex items-center justify-between">
              <h3 class="text-sm font-semibold" style="color: var(--text-primary);">
                <mat-icon class="!text-base align-middle mr-1" style="color: var(--accent-cyan);">history</mat-icon>
                {{ 'FACE_MONITOR.EVENT_LOG' | translate }}
              </h3>
              <span
                class="text-xs font-mono px-2 py-0.5 rounded-full"
                style="background: rgba(6,182,212,0.1); color: var(--accent-cyan);"
              >
                {{ 'FACE_MONITOR.EVENT_COUNT' | translate: { count: faceEvents().length } }}
              </span>
            </div>
            <div class="flex-1 overflow-y-auto max-h-[60vh] p-2 space-y-2">
              @for (evt of faceEvents(); track evt.id) {
                <div
                  class="flex items-center gap-3 px-3 py-2.5 rounded-lg transition-colors"
                  [style.background]="evt.known ? 'rgba(34,197,94,0.05)' : 'rgba(239,68,68,0.05)'"
                  [style.border]="'1px solid ' + (evt.known ? 'rgba(34,197,94,0.15)' : 'rgba(239,68,68,0.15)')"
                >
                  <div
                    class="w-9 h-9 rounded-lg flex items-center justify-center flex-shrink-0"
                    [style.background]="evt.known ? 'rgba(34,197,94,0.15)' : 'rgba(239,68,68,0.15)'"
                  >
                    <mat-icon class="!text-lg" [style.color]="evt.known ? 'var(--accent-green)' : 'var(--accent-red)'">
                      {{ evt.known ? 'check_circle' : 'warning' }}
                    </mat-icon>
                  </div>
                  <div class="flex-1 min-w-0">
                    <p class="text-sm font-medium truncate" style="color: var(--text-primary);">
                      {{ evt.known ? evt.name : ('FACE_MONITOR.UNKNOWN_PERSON' | translate) }}
                    </p>
                    <p class="text-xs" style="color: var(--text-muted);">
                      {{ 'FACE_MONITOR.CONFIDENCE' | translate }} {{ (evt.confidence * 100).toFixed(0) }}% ·
                      {{ evt.timestamp | date: 'HH:mm:ss' }}
                    </p>
                  </div>
                </div>
              } @empty {
                <div class="flex flex-col items-center justify-center py-12" style="color: var(--text-muted);">
                  <mat-icon class="!text-4xl mb-2">face</mat-icon>
                  <p class="text-sm">{{ 'FACE_MONITOR.EMPTY_EVENTS' | translate }}</p>
                </div>
              }
            </div>
          </div>
        </div>
      </div>
    </div>
  `,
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

  private eventCounter = 0;
  private streamSub?: Subscription;

  ngOnInit(): void {
    this.loadPipelines();
    this.listenForFaceEvents();
  }

  pipelineLabel(p: PipelineResponse): string {
    const t = p.model_type ?? this.translate.instant('FACE_MONITOR.PIPELINE_FALLBACK');
    if (p.camera_name && p.model_name) {
      return `${p.camera_name} → ${p.model_name} (${t})`;
    }
    const short = p.id.substring(0, 8);
    return `${t} · ${short}`;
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
