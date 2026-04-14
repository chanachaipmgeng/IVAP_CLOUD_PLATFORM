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
import { DOCUMENT, UpperCasePipe, DatePipe } from '@angular/common';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { Subject, Subscription, bufferTime, filter } from 'rxjs';
import { TranslateModule } from '@ngx-translate/core';
import { WebSocketService } from '../../core/services/websocket.service';
import { PipelineService } from '../../core/services/pipeline.service';
import { PipelineResponse } from '../../core/models';
import { MatSnackBar } from '@angular/material/snack-bar';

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
  @ViewChild('streamCanvas') streamCanvas?: ElementRef<HTMLCanvasElement>;
  @ViewChild('videoContainer') videoContainer?: ElementRef<HTMLDivElement>;

  private document = inject(DOCUMENT);

  private route = inject(ActivatedRoute);
  private destroyRef = inject(DestroyRef);
  private injector = inject(Injector);
  private wsService = inject(WebSocketService);
  private pipelineService = inject(PipelineService);
  private snackBar = inject(MatSnackBar);

  private streamSub: Subscription | null = null;
  private eventsSub: Subscription | null = null;
  private eventSubject = new Subject<Record<string, unknown>>();

  isFullscreen = signal(false);

  pipelineId = signal('');
  pipeline = signal<PipelineResponse | null>(null);
  pipelineLoadError = signal<string | null>(null);

  framesReceived = signal(0);
  lastFrameAt = signal<Date | null>(null);
  streamPending = signal(false);
  detectionEvents = signal<{ event_type: string; confidence: number | null; timestamp: Date }[]>([]);
  totalDetections = signal(0);

  ngOnInit(): void {
    this.document.addEventListener('fullscreenchange', () => {
      this.isFullscreen.set(!!this.document.fullscreenElement);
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
      this.streamPending.set(false);
      this.disconnectStreamOnly();
      this.loadPipeline();
      setTimeout(() => {
        this.connectWebSocket();
        this.connectEventsStream();
      }, 50);
    });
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

  private connectWebSocket(): void {
    this.streamSub?.unsubscribe();
    this.streamPending.set(true);
    this.streamSub = this.wsService.connectStream(this.pipelineId()).subscribe({
      next: (blob) => {
        const url = URL.createObjectURL(blob);
        const img = new Image();
        
        img.onload = () => {
          const canvas = this.streamCanvas?.nativeElement;
          if (canvas) {
            const ctx = canvas.getContext('2d');
            // Keep canvas resolution in sync with incoming frame
            if (canvas.width !== img.width) canvas.width = img.width;
            if (canvas.height !== img.height) canvas.height = img.height;
            
            ctx?.drawImage(img, 0, 0);
          }
          URL.revokeObjectURL(url);
          this.framesReceived.update((n) => n + 1);
          this.lastFrameAt.set(new Date());
          this.streamPending.set(false);
        };

        img.onerror = () => {
          URL.revokeObjectURL(url);
        };

        // Decode the image
        img.src = url;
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
    
    // Clear canvas
    const canvas = this.streamCanvas?.nativeElement;
    if (canvas) {
      const ctx = canvas.getContext('2d');
      ctx?.clearRect(0, 0, canvas.width, canvas.height);
    }
  }

  captureScreenshot(): void {
    const canvas = this.streamCanvas?.nativeElement;
    if (!canvas || canvas.width === 0) return;

    const dataUrl = canvas.toDataURL('image/png');

    const link = document.createElement('a');
    link.href = dataUrl;
    link.download = `screenshot_${this.pipelineId().slice(0, 8)}_${Date.now()}.png`;
    link.click();
  }

  toggleFullscreen(): void {
    const el = this.videoContainer?.nativeElement;
    if (!el) return;

    if (!this.document.fullscreenElement) {
      if (el.requestFullscreen) {
        el.requestFullscreen().catch(() => {});
      }
    } else {
      if (this.document.exitFullscreen) {
        this.document.exitFullscreen();
      }
    }
  }

  togglePipelineStatus(): void {
    const p = this.pipeline();
    if (!p) return;
    
    if (p.status === 'running') {
      this.pipelineService.stop(p.id).subscribe({
        next: (res) => {
           this.pipeline.set(res);
           this.snackBar.open('Pipeline stop signal sent', 'Close', { duration: 3000 });
        },
        error: (err) => this.snackBar.open(err.error?.detail || 'Failed to stop', 'Close', { duration: 3000 })
      });
    } else {
      this.pipelineService.start(p.id).subscribe({
        next: (res) => {
           this.pipeline.set(res);
           this.framesReceived.set(0);
           this.streamPending.set(true);
           this.snackBar.open('Pipeline start signal sent', 'Close', { duration: 3000 });
        },
        error: (err) => this.snackBar.open(err.error?.detail || 'Failed to start', 'Close', { duration: 3000 })
      });
    }
  }

  ngOnDestroy(): void {
    this.disconnectStreamOnly();
    this.eventsSub?.unsubscribe();
  }
}
