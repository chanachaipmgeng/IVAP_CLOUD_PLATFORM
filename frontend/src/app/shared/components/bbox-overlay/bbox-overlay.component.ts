import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  NgZone,
  OnDestroy,
  effect,
  inject,
  input,
  signal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { EMPTY, catchError, switchMap } from 'rxjs';
import { WebSocketService } from '../../../core/services/websocket.service';
import { BboxOverlayBox, BboxOverlayFrame } from '../../../core/models/bbox-overlay.model';

/** Per-track animation state in normalized (0..1) center + size coordinates. */
interface AnimatedBox {
  cx: number;
  cy: number;
  w: number;
  h: number;
  tcx: number;
  tcy: number;
  tw: number;
  th: number;
  alpha: number;
  targetAlpha: number;
  label: string;
  conf: number | null;
  color: string;
  kind: string;
}

/**
 * Transparent canvas overlay that renders **smooth, animated** bounding boxes on
 * top of the live video. It consumes per-frame detection metadata from
 * ``/ws/detections/{pipelineId}`` and interpolates each tracked box toward its
 * latest target every animation frame, so boxes glide and grow/shrink with the
 * object instead of snapping between AI inferences.
 *
 * The overlay sits ``inset-0`` over the media canvas (same layout box) and
 * replicates ``object-contain`` letterboxing from the source aspect so boxes
 * land exactly on the displayed video regardless of element size.
 */
@Component({
  selector: 'app-bbox-overlay',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<canvas
    #cv
    class="absolute inset-0 w-full h-full pointer-events-none select-none"
    [style.opacity]="enabled() ? 1 : 0"
  ></canvas>`,
})
export class BboxOverlayComponent implements OnDestroy {
  private ws = inject(WebSocketService);
  private zone = inject(NgZone);
  private destroyRef = inject(DestroyRef);

  private cv = viewChild<ElementRef<HTMLCanvasElement>>('cv');

  /** Pipeline id whose detection metadata to subscribe to. */
  connectionId = input('', { transform: (v: string) => (v ?? '').trim() });
  /** Master switch (feature flag + per-pipeline). When false nothing renders. */
  enabled = input(true);

  /** Latest source aspect (w/h) so we can letterbox without the media canvas. */
  private sourceW = 1;
  private sourceH = 1;
  private baked = false;

  private boxes = new Map<number, AnimatedBox>();
  private rafId: number | null = null;
  private lastTs = 0;
  private hasData = signal(false);

  constructor() {
    // (Re)subscribe to the detection stream whenever the connection id or the
    // enabled flag changes.
    toObservable(this.connectionId)
      .pipe(
        switchMap((id) => {
          this.reset();
          if (!id || !this.enabled()) {
            return EMPTY;
          }
          return this.ws.connectDetections(id).pipe(catchError(() => EMPTY));
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((frame) => this.onFrame(frame));

    // Start/stop the animation loop with enabled().
    effect(() => {
      if (this.enabled()) {
        this.startLoop();
      } else {
        this.stopLoop();
        this.clearCanvas();
      }
    });
  }

  private onFrame(frame: BboxOverlayFrame): void {
    if (!frame || typeof frame !== 'object') return;
    if (frame.w > 0) this.sourceW = frame.w;
    if (frame.h > 0) this.sourceH = frame.h;
    this.baked = !!frame.baked;
    this.hasData.set(true);

    const seen = new Set<number>();
    for (const b of frame.boxes ?? []) {
      seen.add(b.id);
      this.upsertTarget(b);
    }
    // Boxes no longer reported fade out.
    for (const [id, box] of this.boxes) {
      if (!seen.has(id)) box.targetAlpha = 0;
    }
  }

  private upsertTarget(b: BboxOverlayBox): void {
    const tcx = b.x + b.w / 2;
    const tcy = b.y + b.h / 2;
    const existing = this.boxes.get(b.id);
    if (existing) {
      existing.tcx = tcx;
      existing.tcy = tcy;
      existing.tw = b.w;
      existing.th = b.h;
      existing.targetAlpha = 1;
      existing.label = b.label ?? existing.label;
      existing.conf = typeof b.conf === 'number' ? b.conf : existing.conf;
      existing.color = b.color || existing.color;
      existing.kind = b.kind || existing.kind;
    } else {
      this.boxes.set(b.id, {
        cx: tcx,
        cy: tcy,
        w: b.w,
        h: b.h,
        tcx,
        tcy,
        tw: b.w,
        th: b.h,
        alpha: 0,
        targetAlpha: 1,
        label: b.label ?? '',
        conf: typeof b.conf === 'number' ? b.conf : null,
        color: b.color || '#22d3ee',
        kind: b.kind || 'object',
      });
    }
  }

  private startLoop(): void {
    if (this.rafId != null) return;
    this.lastTs = 0;
    // Run rAF outside Angular so the per-frame draw never schedules change
    // detection (zoneless friendly).
    this.zone.runOutsideAngular(() => {
      const tick = (ts: number) => {
        this.rafId = requestAnimationFrame(tick);
        this.step(ts);
      };
      this.rafId = requestAnimationFrame(tick);
    });
  }

  private stopLoop(): void {
    if (this.rafId != null) {
      cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
  }

  private step(ts: number): void {
    const dt = this.lastTs ? Math.min(0.1, (ts - this.lastTs) / 1000) : 0.016;
    this.lastTs = ts;

    // Critically-damped lerp: fraction of remaining distance to close this
    // frame. tau ~70ms feels responsive yet smooth at 60fps.
    const k = 1 - Math.exp(-dt / 0.07);
    const ka = 1 - Math.exp(-dt / 0.05);

    for (const [id, box] of this.boxes) {
      box.cx += (box.tcx - box.cx) * k;
      box.cy += (box.tcy - box.cy) * k;
      box.w += (box.tw - box.w) * k;
      box.h += (box.th - box.h) * k;
      box.alpha += (box.targetAlpha - box.alpha) * ka;
      if (box.targetAlpha === 0 && box.alpha < 0.02) {
        this.boxes.delete(id);
      }
    }

    this.render();
  }

  private render(): void {
    const canvas = this.cv()?.nativeElement;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const cssW = canvas.clientWidth;
    const cssH = canvas.clientHeight;
    if (cssW === 0 || cssH === 0) return;
    const pw = Math.round(cssW * dpr);
    const ph = Math.round(cssH * dpr);
    if (canvas.width !== pw) canvas.width = pw;
    if (canvas.height !== ph) canvas.height = ph;

    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (!this.enabled() || this.baked) return;

    // object-contain letterbox of the source aspect inside the element box.
    const srcAspect = this.sourceW / this.sourceH;
    const boxAspect = cssW / cssH;
    let dispW: number;
    let dispH: number;
    if (srcAspect > boxAspect) {
      dispW = cssW;
      dispH = cssW / srcAspect;
    } else {
      dispH = cssH;
      dispW = cssH * srcAspect;
    }
    const offX = (cssW - dispW) / 2;
    const offY = (cssH - dispH) / 2;

    ctx.save();
    ctx.scale(dpr, dpr);

    for (const box of this.boxes.values()) {
      if (box.alpha <= 0.01) continue;
      const x = offX + (box.cx - box.w / 2) * dispW;
      const y = offY + (box.cy - box.h / 2) * dispH;
      const w = box.w * dispW;
      const h = box.h * dispH;
      this.drawBox(ctx, x, y, w, h, box);
    }
    ctx.restore();
  }

  /** Draw one beautiful, theme-styled box: tinted fill, glow, corner brackets + label pill. */
  private drawBox(
    ctx: CanvasRenderingContext2D,
    x: number,
    y: number,
    w: number,
    h: number,
    box: AnimatedBox,
  ): void {
    if (w < 1 || h < 1) return;
    const a = Math.max(0, Math.min(1, box.alpha));
    const color = box.color || '#22d3ee';
    const radius = Math.min(10, w / 4, h / 4);

    ctx.save();
    ctx.globalAlpha = a;

    // Subtle inner tint.
    ctx.beginPath();
    this.roundRect(ctx, x, y, w, h, radius);
    ctx.fillStyle = this.hexToRgba(color, 0.08);
    ctx.fill();

    // Glowing rounded outline.
    ctx.lineWidth = 2;
    ctx.strokeStyle = color;
    ctx.shadowColor = color;
    ctx.shadowBlur = 10;
    ctx.beginPath();
    this.roundRect(ctx, x, y, w, h, radius);
    ctx.stroke();
    ctx.shadowBlur = 0;

    // Corner brackets for a targeting-reticle look.
    const corner = Math.min(18, w / 3, h / 3);
    ctx.lineWidth = 3;
    ctx.lineCap = 'round';
    ctx.beginPath();
    // top-left
    ctx.moveTo(x, y + corner);
    ctx.lineTo(x, y + radius);
    ctx.arcTo(x, y, x + radius, y, radius);
    ctx.lineTo(x + corner, y);
    // top-right
    ctx.moveTo(x + w - corner, y);
    ctx.lineTo(x + w - radius, y);
    ctx.arcTo(x + w, y, x + w, y + radius, radius);
    ctx.lineTo(x + w, y + corner);
    // bottom-right
    ctx.moveTo(x + w, y + h - corner);
    ctx.lineTo(x + w, y + h - radius);
    ctx.arcTo(x + w, y + h, x + w - radius, y + h, radius);
    ctx.lineTo(x + w - corner, y + h);
    // bottom-left
    ctx.moveTo(x + corner, y + h);
    ctx.lineTo(x + radius, y + h);
    ctx.arcTo(x, y + h, x, y + h - radius, radius);
    ctx.lineTo(x, y + h - corner);
    ctx.stroke();

    // Label pill above the box (or inside if no room).
    const label = this.formatLabel(box);
    if (label) {
      const fontSize = 13;
      ctx.font = `600 ${fontSize}px "Inter", system-ui, sans-serif`;
      const padX = 7;
      const padY = 4;
      const textW = ctx.measureText(label).width;
      const pillW = textW + padX * 2;
      const pillH = fontSize + padY * 2;
      let px = x;
      let py = y - pillH - 4;
      if (py < 0) py = y + 4;
      if (px + pillW > x + w + pillW) px = x;

      ctx.beginPath();
      this.roundRect(ctx, px, py, pillW, pillH, 5);
      ctx.fillStyle = this.hexToRgba(color, 0.92);
      ctx.fill();

      ctx.fillStyle = this.readableTextColor(color);
      ctx.textBaseline = 'middle';
      ctx.fillText(label, px + padX, py + pillH / 2 + 0.5);
    }

    ctx.restore();
  }

  private formatLabel(box: AnimatedBox): string {
    const base = (box.label || '').trim();
    if (box.conf != null && !Number.isNaN(box.conf)) {
      const pct = Math.round(box.conf * 100);
      return base ? `${base} ${pct}%` : `${pct}%`;
    }
    return base;
  }

  private roundRect(
    ctx: CanvasRenderingContext2D,
    x: number,
    y: number,
    w: number,
    h: number,
    r: number,
  ): void {
    const rr = Math.max(0, Math.min(r, w / 2, h / 2));
    ctx.moveTo(x + rr, y);
    ctx.arcTo(x + w, y, x + w, y + h, rr);
    ctx.arcTo(x + w, y + h, x, y + h, rr);
    ctx.arcTo(x, y + h, x, y, rr);
    ctx.arcTo(x, y, x + w, y, rr);
    ctx.closePath();
  }

  private hexToRgba(hex: string, alpha: number): string {
    const { r, g, b } = this.parseHex(hex);
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
  }

  private readableTextColor(hex: string): string {
    const { r, g, b } = this.parseHex(hex);
    // Relative luminance — dark text on bright pills, white otherwise.
    const lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
    return lum > 0.6 ? '#0a0e17' : '#ffffff';
  }

  private parseHex(hex: string): { r: number; g: number; b: number } {
    let h = (hex || '').replace('#', '');
    if (h.length === 3) {
      h = h.split('').map((c) => c + c).join('');
    }
    const n = parseInt(h, 16);
    if (Number.isNaN(n) || h.length !== 6) {
      return { r: 34, g: 211, b: 238 };
    }
    return { r: (n >> 16) & 255, g: (n >> 8) & 255, b: n & 255 };
  }

  private clearCanvas(): void {
    const canvas = this.cv()?.nativeElement;
    const ctx = canvas?.getContext('2d');
    if (canvas && ctx) ctx.clearRect(0, 0, canvas.width, canvas.height);
  }

  private reset(): void {
    this.boxes.clear();
    this.baked = false;
    this.hasData.set(false);
    this.clearCanvas();
  }

  ngOnDestroy(): void {
    this.stopLoop();
  }
}
