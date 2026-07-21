import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  OnDestroy,
  input,
  output,
  viewChild,
  effect,
  signal,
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
        (loadedmetadata)="onVideoResize()"
        (resize)="onVideoResize()"
      ></video>
    </div>
  `,
})
export class WebrtcVideoSurfaceComponent implements OnDestroy {
  videoRef = viewChild<ElementRef<HTMLVideoElement>>('videoEl');

  /** The WHEP endpoint URL e.g. http://localhost:8889/mystream/whep */
  url = input.required<string>();
  
  hostClass = input('relative w-full h-full flex items-center justify-center');
  hostBg = input<string | undefined>(undefined);
  videoClass = input('w-full h-full object-contain');
  
  muted = input(true);
  controls = input(false);

  connected = output<void>();
  videoError = output<string>();

  videoWidth = signal(0);
  videoHeight = signal(0);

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


  ngOnDestroy() {
    this.disconnect();
  }

  onVideoResize() {
    const video = this.videoRef()?.nativeElement;
    if (video) {
      this.videoWidth.set(video.videoWidth);
      this.videoHeight.set(video.videoHeight);
    }
  }

  private async connect() {
    this.disconnect();
    
    // give Angular a microtask to update videoRef if component just initialized
    await Promise.resolve();

    const currentUrl = this.url();
    if (!currentUrl) return;

    this.abortController = new AbortController();

      let attempt = 0;
      while (!this.abortController.signal.aborted) {
        attempt++;
        try {
          this.pc = new RTCPeerConnection();
          
          this.pc.addTransceiver('video', { direction: 'recvonly' });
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

          if (this.pc.iceGatheringState !== 'complete') {
            await new Promise<void>((resolve) => {
              const checkState = () => {
                if (this.pc?.iceGatheringState === 'complete') {
                  this.pc.removeEventListener('icegatheringstatechange', checkState);
                  resolve();
                }
              };
              this.pc!.addEventListener('icegatheringstatechange', checkState);
              setTimeout(resolve, 2000);
            });
          }

          if (this.abortController.signal.aborted) break;

          const res = await fetch(currentUrl, {
            method: 'POST',
            headers: { 'Content-Type': 'application/sdp' },
            body: this.pc.localDescription!.sdp,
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
          if (this.abortController.signal.aborted) break;
          await this.pc.setRemoteDescription({ type: 'answer', sdp: answerSdp });
          
          // Connection successful, exit retry loop
          break;

        } catch (err) {
          if (this.pc) {
            this.pc.close();
            this.pc = null;
          }
          if ((err instanceof Error && err.name === 'AbortError') || this.abortController?.signal.aborted) {
            break;
          }
          if (attempt >= 10) {
            console.error('WebRTC max retries reached:', err);
            this.videoError.emit((err instanceof Error && err.message) || 'WebRTC connection failed after retries');
            break;
          }
          console.warn(`WebRTC connection failed (attempt ${attempt}/10). Retrying in 2s...`, err);
          await new Promise((resolve) => setTimeout(resolve, 2000));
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
