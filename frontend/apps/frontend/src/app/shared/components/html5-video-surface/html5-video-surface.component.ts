import {
  Component,
  effect,
  ElementRef,
  input,
  output,
  untracked,
  viewChild,
} from '@angular/core';
import Hls from 'hls.js';
import { isHlsManifestUrl } from '../../../core/utils/hls-url';

/**
 * ตัวเล่น HTML5 `<video>` — รองรับ progressive (src ตรง) และ **HLS (.m3u8)** ผ่าน hls.js
 * (Chrome/Firefox/Edge); Safari ใช้ native HLS เมื่อรองรับ
 */
@Component({
  selector: 'app-html5-video-surface',
  standalone: true,
  template: `
    <div [class]="hostClass()" [style.background]="hostBg() ?? null">
      <video
        #videoEl
        [attr.controls]="controls() ? '' : null"
        [attr.autoplay]="autoplay() ? '' : null"
        [muted]="muted()"
        playsinline
        [attr.preload]="preload()"
        [class]="videoClass()"
        (loadstart)="videoLoadstart.emit($event)"
        (canplay)="videoCanplay.emit($event)"
        (loadedmetadata)="videoLoadedmetadata.emit($event)"
        (timeupdate)="videoTimeupdate.emit($event)"
        (error)="videoError.emit($event)"
        (ended)="videoEnded.emit()"
      >
        Your browser does not support HTML video.
      </video>
    </div>
  `,
})
export class Html5VideoSurfaceComponent {
  private videoEl = viewChild<ElementRef<HTMLVideoElement>>('videoEl');

  /** class บน div ห่อรอบ `<video>` (เช่น rounded + border M3) */
  hostClass = input('');
  hostBg = input<string | undefined>(undefined);

  src = input<string | null>(null);
  controls = input(true);
  autoplay = input(false);
  muted = input(false);
  preload = input<'none' | 'metadata' | 'auto'>('metadata');
  /** class บนแท็ก `<video>` */
  videoClass = input('w-full max-h-72 object-contain bg-stream-stage');

  /**
   * auto: ใช้ hls.js เมื่อ URL ลงท้าย .m3u8 (และเบราว์เซอร์รองรับ)
   * force: พยายามใช้ hls.js แม้ไม่มี .m3u8 (กรณี URL พิเศษ)
   * off: ไม่ใช้ hls.js — พึ่ง native เท่านั้น (เช่น Safari กับ m3u8)
   */
  hlsMode = input<'auto' | 'force' | 'off'>('auto');

  videoLoadstart = output<Event>();
  videoCanplay = output<Event>();
  videoLoadedmetadata = output<Event>();
  videoTimeupdate = output<Event>();
  videoError = output<Event>();
  videoEnded = output<void>();

  private hls: Hls | null = null;

  constructor() {
    effect((onCleanup) => {
      const url = (this.src() ?? '').trim();
      const mode = this.hlsMode();
      const ref = this.videoEl();
      onCleanup(() => this.detachHls());
      if (!ref) return;
      const video = ref.nativeElement;
      untracked(() => this.applySource(video, url, mode));
    });
  }

  nativeVideo(): HTMLVideoElement | null {
    return this.videoEl()?.nativeElement ?? null;
  }

  private detachHls(): void {
    if (this.hls) {
      try {
        this.hls.destroy();
      } catch {
        /* ignore */
      }
      this.hls = null;
    }
  }

  private applySource(video: HTMLVideoElement, url: string, mode: 'auto' | 'force' | 'off'): void {
    this.detachHls();
    video.removeAttribute('src');

    if (!url) {
      video.load();
      return;
    }

    const wantHls =
      mode !== 'off' && (mode === 'force' || (mode === 'auto' && isHlsManifestUrl(url)));

    if (wantHls && Hls.isSupported()) {
      this.hls = new Hls({
        enableWorker: true,
        lowLatencyMode: false,
        // ลดโอกาสแตกเมื่อหลายการ์ดเปิดพร้อมกัน
        maxBufferLength: 20,
        maxMaxBufferLength: 40,
      });
      this.hls.on(Hls.Events.ERROR, (_ev, data) => {
        if (!data.fatal) return;
        this.detachHls();
        this.videoError.emit(new Event('error'));
      });
      this.hls.loadSource(url);
      this.hls.attachMedia(video);
      this.hls.on(Hls.Events.MANIFEST_PARSED, () => {
        if (this.autoplay()) {
          void video.play().catch(() => undefined);
        }
      });
      return;
    }

    if (wantHls && video.canPlayType('application/vnd.apple.mpegurl')) {
      video.src = url;
      video.load();
      if (this.autoplay()) {
        void video.play().catch(() => undefined);
      }
      return;
    }

    video.src = url;
    video.load();
    if (this.autoplay()) {
      void video.play().catch(() => undefined);
    }
  }
}
