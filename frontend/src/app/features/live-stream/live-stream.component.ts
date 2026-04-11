import { Component, ElementRef, OnDestroy, OnInit, ViewChild, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { Subscription } from 'rxjs';
import { WebSocketService } from '../../core/services/websocket.service';

@Component({
  selector: 'app-live-stream',
  standalone: true,
  imports: [MatCardModule, MatButtonModule, MatIconModule],
  templateUrl: './live-stream.component.html',
})
export class LiveStreamComponent implements OnInit, OnDestroy {
  @ViewChild('streamImage') streamImage!: ElementRef<HTMLImageElement>;

  private route = inject(ActivatedRoute);
  private wsService = inject(WebSocketService);
  private subscription: Subscription | null = null;

  pipelineId = '';
  connected = false;

  ngOnInit(): void {
    this.pipelineId = this.route.snapshot.paramMap.get('pipelineId')!;
    this.connect();
  }

  connect(): void {
    this.subscription = this.wsService.connectStream(this.pipelineId).subscribe({
      next: (blob) => {
        const url = URL.createObjectURL(blob);
        if (this.streamImage?.nativeElement) {
          const prev = this.streamImage.nativeElement.src;
          this.streamImage.nativeElement.src = url;
          if (prev.startsWith('blob:')) URL.revokeObjectURL(prev);
        }
        this.connected = true;
      },
      error: () => (this.connected = false),
      complete: () => (this.connected = false),
    });
  }

  ngOnDestroy(): void {
    this.subscription?.unsubscribe();
  }
}
