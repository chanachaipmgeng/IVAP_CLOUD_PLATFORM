import { Component, ElementRef, input, output, viewChild } from '@angular/core';

/**
 * ตัวเล่น HTML5 `<video>` ชุดเดียวกันทั้งแอป — wrapper + class มาตรฐาน และ forward events
 * สำหรับควบคุม seek/รับ stream ใช้ `nativeVideo()` จาก parent
 */
@Component({
  selector: 'app-html5-video-surface',
  standalone: true,
  template: `
    <div [class]="hostClass()" [style.background]="hostBg() ?? null">
      <video
        #videoEl
        [attr.src]="src() || null"
        [attr.controls]="controls() ? '' : null"
        [attr.autoplay]="autoplay() ? '' : null"
        [muted]="muted()"
        playsinline
        [attr.preload]="preload()"
        [class]="videoClass()"
        (loadstart)="loadstart.emit($event)"
        (canplay)="canplay.emit($event)"
        (loadedmetadata)="loadedmetadata.emit($event)"
        (timeupdate)="timeupdate.emit($event)"
        (error)="error.emit($event)"
        (ended)="ended.emit()"
      >
        Your browser does not support HTML video.
      </video>
    </div>
  `,
})
export class Html5VideoSurfaceComponent {
  private videoEl = viewChild<ElementRef<HTMLVideoElement>>('videoEl');

  /** class บน div ห่อรอบ `<video>` (เช่น rounded + cyber-border) */
  hostClass = input('');
  hostBg = input<string | undefined>(undefined);

  src = input<string | null>(null);
  controls = input(true);
  autoplay = input(false);
  muted = input(false);
  preload = input<'none' | 'metadata' | 'auto'>('metadata');
  /** class บนแท็ก `<video>` */
  videoClass = input('w-full max-h-72 object-contain bg-black');

  loadstart = output<Event>();
  canplay = output<Event>();
  loadedmetadata = output<Event>();
  timeupdate = output<Event>();
  error = output<Event>();
  /** Fired เมื่อ <video> เล่นจบ — ภายนอกใช้สำหรับ auto-play next */
  ended = output<void>();

  nativeVideo(): HTMLVideoElement | null {
    return this.videoEl()?.nativeElement ?? null;
  }
}
