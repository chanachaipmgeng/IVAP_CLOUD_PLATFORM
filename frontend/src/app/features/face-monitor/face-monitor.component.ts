import { Component, DestroyRef, ElementRef, OnInit, ViewChild, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subscription } from 'rxjs';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSelectModule } from '@angular/material/select';
import { MatFormFieldModule } from '@angular/material/form-field';
import { FormsModule } from '@angular/forms';
import { DatePipe } from '@angular/common';
import { PipelineService } from '../../core/services/pipeline.service';
import { WebSocketService } from '../../core/services/websocket.service';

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
  imports: [MatButtonModule, MatIconModule, MatSelectModule, MatFormFieldModule, FormsModule, DatePipe],
  template: `
    <div class="space-y-4">
      <div class="flex items-center justify-between flex-wrap gap-4">
        <div>
          <h1 class="text-2xl font-bold" style="color: var(--text-primary);">Live Face Monitor</h1>
          <p class="text-sm mt-1" style="color: var(--text-muted);">Real-time face recognition from camera feed</p>
        </div>
        <mat-form-field appearance="outline" class="!w-64">
          <mat-label>Select Pipeline</mat-label>
          <mat-select [(value)]="selectedPipeline" (selectionChange)="onPipelineChange()">
            @for (p of pipelines(); track p.id) {
              <mat-option [value]="p.id">{{ p.name }}</mat-option>
            }
          </mat-select>
        </mat-form-field>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <!-- Video feed -->
        <div class="lg:col-span-2">
          <div class="rounded-xl overflow-hidden cyber-border" style="background: var(--bg-card);">
            <div class="aspect-video bg-black flex items-center justify-center relative">
              @if (streaming()) {
                <img #streamImg alt="live stream" class="w-full h-full object-contain" />
              } @else {
                <div class="text-center" style="color: var(--text-muted);">
                  <mat-icon class="!text-5xl !w-12 !h-12 mb-2">videocam_off</mat-icon>
                  <p>เลือก Pipeline เพื่อเริ่มดูสด</p>
                </div>
              }

              @if (streaming()) {
                <div class="absolute top-3 left-3 flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium"
                     style="background: rgba(239,68,68,0.8); color: white;">
                  <span class="w-2 h-2 rounded-full bg-white animate-pulse"></span> LIVE
                </div>
              }
            </div>
          </div>
        </div>

        <!-- Face event log -->
        <div class="lg:col-span-1">
          <div class="rounded-xl cyber-border h-full flex flex-col" style="background: var(--bg-card);">
            <div class="px-4 py-3 border-b border-gray-800 flex items-center justify-between">
              <h3 class="text-sm font-semibold" style="color: var(--text-primary);">
                <mat-icon class="!text-base align-middle mr-1" style="color: var(--accent-cyan);">history</mat-icon>
                Event Log
              </h3>
              <span class="text-xs font-mono px-2 py-0.5 rounded-full" style="background: rgba(6,182,212,0.1); color: var(--accent-cyan);">
                {{ faceEvents().length }} events
              </span>
            </div>
            <div class="flex-1 overflow-y-auto max-h-[60vh] p-2 space-y-2">
              @for (evt of faceEvents(); track evt.id) {
                <div class="flex items-center gap-3 px-3 py-2.5 rounded-lg transition-colors"
                     [style.background]="evt.known ? 'rgba(34,197,94,0.05)' : 'rgba(239,68,68,0.05)'"
                     [style.border]="'1px solid ' + (evt.known ? 'rgba(34,197,94,0.15)' : 'rgba(239,68,68,0.15)')">
                  <div class="w-9 h-9 rounded-lg flex items-center justify-center flex-shrink-0"
                       [style.background]="evt.known ? 'rgba(34,197,94,0.15)' : 'rgba(239,68,68,0.15)'">
                    <mat-icon class="!text-lg" [style.color]="evt.known ? 'var(--accent-green)' : 'var(--accent-red)'">
                      {{ evt.known ? 'check_circle' : 'warning' }}
                    </mat-icon>
                  </div>
                  <div class="flex-1 min-w-0">
                    <p class="text-sm font-medium truncate" style="color: var(--text-primary);">
                      {{ evt.known ? evt.name : 'บุคคลแปลกหน้า' }}
                    </p>
                    <p class="text-xs" style="color: var(--text-muted);">
                      ความมั่นใจ {{ (evt.confidence * 100).toFixed(0) }}% · {{ evt.timestamp | date:'HH:mm:ss' }}
                    </p>
                  </div>
                </div>
              } @empty {
                <div class="flex flex-col items-center justify-center py-12" style="color: var(--text-muted);">
                  <mat-icon class="!text-4xl mb-2">face</mat-icon>
                  <p class="text-sm">ยังไม่มีการตรวจจับใบหน้า</p>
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

  @ViewChild('streamImg') streamImg!: ElementRef<HTMLImageElement>;

  pipelines = signal<any[]>([]);
  selectedPipeline = '';
  streaming = signal(false);
  faceEvents = signal<FaceEvent[]>([]);

  private eventCounter = 0;
  private streamSub?: Subscription;

  ngOnInit(): void {
    this.loadPipelines();
    this.listenForFaceEvents();
  }

  private loadPipelines(): void {
    this.pipelineService.list().subscribe({
      next: (data: any) => this.pipelines.set(Array.isArray(data) ? data : data.items ?? []),
    });
  }

  onPipelineChange(): void {
    if (!this.selectedPipeline) return;
    this.connectStream();
  }

  private connectStream(): void {
    this.streamSub?.unsubscribe();
    this.streaming.set(true);

    this.streamSub = this.wsService.connectStream(this.selectedPipeline)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (blob: Blob) => {
          if (!this.streamImg) return;
          const objectUrl = URL.createObjectURL(blob);
          this.streamImg.nativeElement.src = objectUrl;
          setTimeout(() => URL.revokeObjectURL(objectUrl), 100);
        },
        error: () => this.streaming.set(false),
        complete: () => this.streaming.set(false),
      });
  }

  private listenForFaceEvents(): void {
    this.wsService.connectEvents()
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
            const name = det.matched_user || (det.label === 'face:Unknown' ? 'Unknown' : det.label?.replace('face:', '') || 'Unknown');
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
