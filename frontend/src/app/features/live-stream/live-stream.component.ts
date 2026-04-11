import { Component, ElementRef, OnDestroy, OnInit, ViewChild, inject, signal } from '@angular/core';
import { SlicePipe, UpperCasePipe } from '@angular/common';
import { ActivatedRoute } from '@angular/router';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { DatePipe } from '@angular/common';
import { Subscription } from 'rxjs';
import Hls from 'hls.js';
import { WebSocketService } from '../../core/services/websocket.service';

type StreamMode = 'websocket' | 'hls';

@Component({
  selector: 'app-live-stream',
  standalone: true,
  imports: [SlicePipe, UpperCasePipe, DatePipe, MatCardModule, MatButtonModule, MatIconModule, MatButtonToggleModule],
  templateUrl: './live-stream.component.html',
})
export class LiveStreamComponent implements OnInit, OnDestroy {
  @ViewChild('streamImage') streamImage!: ElementRef<HTMLImageElement>;
  @ViewChild('hlsVideo') hlsVideo!: ElementRef<HTMLVideoElement>;

  private route = inject(ActivatedRoute);
  private wsService = inject(WebSocketService);
  private subscription: Subscription | null = null;
  private hls: Hls | null = null;
  private eventSubscription: Subscription | null = null;

  pipelineId = signal('');
  connected = signal(false);
  mode = signal<StreamMode>('websocket');
  hlsUrl = signal('');
  detectionEvents = signal<{ event_type: string; confidence: number; timestamp: Date }[]>([]);
  totalDetections = signal(0);

  ngOnInit(): void {
    this.pipelineId.set(this.route.snapshot.paramMap.get('pipelineId')!);
    this.connectWebSocket();
    this.subscribeEvents();
  }

  private subscribeEvents(): void {
    this.eventSubscription = this.wsService.connectEvents().subscribe({
      next: (event: Record<string, unknown>) => {
        if (event['pipeline_id'] === this.pipelineId()) {
          this.totalDetections.update((v) => v + 1);
          this.detectionEvents.update((events) => {
            const updated = [{
              event_type: event['event_type'] as string,
              confidence: event['confidence'] as number,
              timestamp: new Date(),
            }, ...events];
            return updated.length > 10 ? updated.slice(0, 10) : updated;
          });
        }
      },
    });
  }

  switchMode(newMode: StreamMode): void {
    this.disconnect();
    this.mode.set(newMode);
    if (newMode === 'websocket') {
      this.connectWebSocket();
    } else {
      this.connectHls();
    }
  }

  private connectWebSocket(): void {
    this.subscription = this.wsService.connectStream(this.pipelineId()).subscribe({
      next: (blob) => {
        const url = URL.createObjectURL(blob);
        if (this.streamImage?.nativeElement) {
          const prev = this.streamImage.nativeElement.src;
          this.streamImage.nativeElement.src = url;
          if (prev.startsWith('blob:')) URL.revokeObjectURL(prev);
        }
        this.connected.set(true);
      },
      error: () => this.connected.set(false),
      complete: () => this.connected.set(false),
    });
  }

  private connectHls(): void {
    if (!this.hlsUrl()) return;

    if (Hls.isSupported()) {
      this.hls = new Hls({ liveDurationInfinity: true });
      this.hls.loadSource(this.hlsUrl());
      this.hls.attachMedia(this.hlsVideo.nativeElement);
      this.hls.on(Hls.Events.MANIFEST_PARSED, () => {
        this.hlsVideo.nativeElement.play();
        this.connected.set(true);
      });
      this.hls.on(Hls.Events.ERROR, () => {
        this.connected.set(false);
      });
    } else if (this.hlsVideo.nativeElement.canPlayType('application/vnd.apple.mpegurl')) {
      this.hlsVideo.nativeElement.src = this.hlsUrl();
      this.hlsVideo.nativeElement.play();
      this.connected.set(true);
    }
  }

  private disconnect(): void {
    this.connected.set(false);
    this.subscription?.unsubscribe();
    this.subscription = null;
    if (this.hls) {
      this.hls.destroy();
      this.hls = null;
    }
  }

  captureScreenshot(): void {
    const imgEl = this.streamImage?.nativeElement;
    if (!imgEl || !imgEl.src) return;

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
    this.disconnect();
    this.eventSubscription?.unsubscribe();
  }
}
