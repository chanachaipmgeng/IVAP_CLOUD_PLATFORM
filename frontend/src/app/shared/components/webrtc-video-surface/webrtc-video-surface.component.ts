import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  OnDestroy,
  OnInit,
  input,
  output,
  viewChild,
  effect,
} from '@angular/core';

@Component({
  selector: 'app-webrtc-video-surface',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div [class]="hostClass()" [style.background]="hostBg()">
      <video
        #videoEl
        [class]="videoClass()"
        [autoplay]="true"
        [muted]="muted()"
        [controls]="controls()"
        playsinline
      ></video>
    </div>
  `,
})
export class WebrtcVideoSurfaceComponent implements OnInit, OnDestroy {
  videoRef = viewChild<ElementRef<HTMLVideoElement>>('videoEl');

  /** The WHEP endpoint URL e.g. http://localhost:8889/mystream/whep */
  url = input.required<string>();
  
  hostClass = input('relative w-full h-full flex items-center justify-center');
  hostBg = input<string | undefined>(undefined);
  videoClass = input('w-full h-full object-contain');
  
  muted = input(true);
  controls = input(false);

  connected = output<void>();
  error = output<string>();

  private pc: RTCPeerConnection | null = null;
  private abortController: AbortController | null = null;

  constructor() {
    effect(() => {
      const u = this.url();
      if (u) {
        this.connect();
      } else {
        this.disconnect();
      }
    });
  }

  ngOnInit() {
  }

  ngOnDestroy() {
    this.disconnect();
  }

  private async connect() {
    this.disconnect();
    
    // give Angular a microtask to update videoRef if component just initialized
    await Promise.resolve();

    const currentUrl = this.url();
    if (!currentUrl) return;

    this.abortController = new AbortController();

    try {
      this.pc = new RTCPeerConnection();
      
      this.pc.addTransceiver('video', { direction: 'recvonly' });
      // add audio if needed, but video is required
      this.pc.addTransceiver('audio', { direction: 'recvonly' });

      this.pc.ontrack = (event) => {
        const video = this.videoRef()?.nativeElement;
        if (video && video.srcObject !== event.streams[0]) {
          video.srcObject = event.streams[0];
          this.connected.emit();
        }
      };

      const offer = await this.pc.createOffer();
      await this.pc.setLocalDescription(offer);

      const res = await fetch(currentUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/sdp' },
        body: offer.sdp,
        signal: this.abortController.signal
      });

      if (!res.ok) {
        const detail = (await res.text()).trim().slice(0, 120);
        throw new Error(
          detail
            ? `WHEP HTTP ${res.status}: ${detail}`
            : `WHEP connection failed (HTTP ${res.status} ${res.statusText})`,
        );
      }

      const answerSdp = await res.text();
      await this.pc.setRemoteDescription({ type: 'answer', sdp: answerSdp });

    } catch (err: any) {
      if (err.name !== 'AbortError') {
        console.error('WebRTC error:', err);
        this.error.emit(err.message || 'WebRTC connection failed');
      }
    }
  }

  private disconnect() {
    if (this.abortController) {
      this.abortController.abort();
      this.abortController = null;
    }
    if (this.pc) {
      this.pc.close();
      this.pc = null;
    }
    const video = this.videoRef()?.nativeElement;
    if (video) {
      video.srcObject = null;
    }
  }

  nativeVideo(): HTMLVideoElement | null {
    return this.videoRef()?.nativeElement ?? null;
  }
}
