import {
  Component,
  DestroyRef,
  ElementRef,
  Injector,
  OnDestroy,
  OnInit,
  ViewChild,
  afterNextRender,
  inject,
  signal,
} from '@angular/core';
import { UpperCasePipe } from '@angular/common';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { DatePipe } from '@angular/common';
import { Subscription } from 'rxjs';
import { TranslateModule } from '@ngx-translate/core';
import { WebSocketService } from '../../core/services/websocket.service';
import { PipelineService } from '../../core/services/pipeline.service';
import { PipelineResponse } from '../../core/models';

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
    MatProgressSpinnerModule,
  ],
  templateUrl: './live-stream.component.html',
})
export class LiveStreamComponent implements OnInit, OnDestroy {
  @ViewChild('streamImage') streamImage?: ElementRef<HTMLImageElement>;

  private route = inject(ActivatedRoute);
  private destroyRef = inject(DestroyRef);
  private injector = inject(Injector);
  private wsService = inject(WebSocketService);
  private pipelineService = inject(PipelineService);

  private streamSub: Subscription | null = null;

  pipelineId = signal('');
  pipeline = signal<PipelineResponse | null>(null);
  pipelineLoadError = signal<string | null>(null);

  framesReceived = signal(0);
  lastFrameAt = signal<Date | null>(null);
  streamPending = signal(false);
  detectionEvents = signal<{ event_type: string; confidence: number | null; timestamp: Date }[]>([]);
  totalDetections = signal(0);

  ngOnInit(): void {
    this.route.paramMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((pm) => {
      const id = pm.get('pipelineId');
      if (!id) return;
      this.pipelineId.set(id);
      this.framesReceived.set(0);
      this.lastFrameAt.set(null);
      this.streamPending.set(false);
      this.disconnectStreamOnly();
      this.loadPipeline();
      afterNextRender(() => this.connectWebSocket(), { injector: this.injector });
    });

    this.wsService
      .connectEvents()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (event: Record<string, unknown>) => {
          if (event['pipeline_id'] === this.pipelineId()) {
            this.totalDetections.update((v) => v + 1);
            const conf = event['confidence'];
            const c =
              typeof conf === 'number'
                ? conf
                : conf != null && !Number.isNaN(Number(conf))
                  ? Number(conf)
                  : null;
            this.detectionEvents.update((events) => {
              const updated = [
                {
                  event_type: (event['event_type'] as string) || 'event',
                  confidence: c,
                  timestamp: new Date(),
                },
                ...events,
              ];
              return updated.length > 12 ? updated.slice(0, 12) : updated;
            });
          }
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

  private connectWebSocket(): void {
    this.streamSub?.unsubscribe();
    this.streamPending.set(true);
    this.streamSub = this.wsService.connectStream(this.pipelineId()).subscribe({
      next: (blob) => {
        const el = this.streamImage?.nativeElement;
        if (!el) return;
        const url = URL.createObjectURL(blob);
        const prev = el.src;
        el.src = url;
        this.framesReceived.update((n) => n + 1);
        this.lastFrameAt.set(new Date());
        this.streamPending.set(false);
        if (prev.startsWith('blob:')) {
          const revoke = prev;
          setTimeout(() => URL.revokeObjectURL(revoke), 280);
        }
      },
      error: () => {
        this.streamPending.set(false);
        this.framesReceived.set(0);
      },
      complete: () => {
        this.streamPending.set(false);
      },
    });
  }

  hasLiveSignal(): boolean {
    return this.framesReceived() > 0;
  }

  private disconnectStreamOnly(): void {
    this.streamSub?.unsubscribe();
    this.streamSub = null;
    const el = this.streamImage?.nativeElement;
    if (el?.src?.startsWith('blob:')) {
      URL.revokeObjectURL(el.src);
      el.removeAttribute('src');
    }
  }

  captureScreenshot(): void {
    const imgEl = this.streamImage?.nativeElement;
    if (!imgEl || !imgEl.src || !imgEl.complete) return;

    const canvas = document.createElement('canvas');
    canvas.width = imgEl.naturalWidth || imgEl.width;
    canvas.height = imgEl.naturalHeight || imgEl.height;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    ctx.drawImage(imgEl, 0, 0);
    const dataUrl = canvas.toDataURL('image/png');

    const link = document.createElement('a');
    link.href = dataUrl;
    link.download = `screenshot_${this.pipelineId().slice(0, 8)}_${Date.now()}.png`;
    link.click();
  }

  ngOnDestroy(): void {
    this.disconnectStreamOnly();
  }
}
