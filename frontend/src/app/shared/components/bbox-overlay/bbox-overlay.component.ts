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
  output,
  signal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { EMPTY, catchError, switchMap, combineLatest } from 'rxjs';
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
  /** Velocity of normalized center/size (units per second) from recent AI updates. */
  velCx: number;
  velCy: number;
  velW: number;
  velH: number;
  /** ``performance.now()`` when ``tcx``/``tcy``/``tw``/``th`` were last set. */
  metaPerf: number;
  /** Consecutive metadata frames seen — hide until stable to avoid startup ghost boxes. */
  stableCount: number;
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

  /** Switch to a lighter draw path when many boxes are on screen. */
  private static readonly LITE_BOX_THRESHOLD = 8;
  /** Critically-damped time constant for position/size (seconds). */
  private static readonly POSITION_TAU = 0.028;
  /** Max forward prediction between AI metadata updates (seconds). */
  private static readonly MAX_EXTRAP_SEC = 0.2;
  /** Ignore sub-pixel normalized jitter when estimating velocity. */
  private static readonly VEL_DEADZONE = 0.003;
  private static readonly SIZE_DEADZONE = 0.002;
  /** Snap lerp target when within this normalized distance. */
  private static readonly SNAP_EPS = 0.0015;

  private cv = viewChild<ElementRef<HTMLCanvasElement>>('cv');

  /** Pipeline id whose detection metadata to subscribe to (legacy WS when not multiplexed). */
  connectionId = input('', { transform: (v: string) => (v ?? '').trim() });
  /** When true, read ``detectionFrame`` instead of opening ``/ws/detections`` */
  multiplexed = input(false);
  /** Detection metadata from the multiplexed pipeline stream WS. */
  detectionFrame = input<BboxOverlayFrame | null>(null);
  /** Actual decoded video bitmap width (from sibling canvas) for letterbox sync. */
  videoFrameW = input(0);
  /** Actual decoded video bitmap height (from sibling canvas) for letterbox sync. */
  videoFrameH = input(0);
  /** Master switch (feature flag + per-pipeline). When false nothing renders. */
  enabled = input(true);
  /**
   * Delay (ms) before applying legacy-WS detection metadata, to compensate for the
   * extra video latency in WebRTC (worker→ffmpeg→MediaMTX→WHEP). 0 = apply
   * immediately (multiplexed/ws_canvas keeps 0 since video + meta share one path).
   */
  metaDelayMs = input(0);

  /** Emits the viewport to center on (normalized 0..1) and the recommended zoom scale. */
  targetViewPort = output<{cx: number, cy: number, scale: number} | null>();

  /** Latest source aspect (w/h) so we can letterbox without the media canvas. */
  private sourceW = 1;
  private sourceH = 1;
  private baked = false;

  private boxes = new Map<number, AnimatedBox>();
  /** Legacy-WS meta frames buffered until ``dueAt`` (rAF clock) when metaDelayMs > 0. */
  private pendingMeta: { frame: BboxOverlayFrame; dueAt: number }[] = [];
  private rafId: number | null = null;
  private lastTs = 0;
  private hasData = signal(false);
  private trackedConnectionId = '';

  constructor() {
    effect(() => {
      const id = this.connectionId();
      if (this.multiplexed() && id !== this.trackedConnectionId) {
        this.trackedConnectionId = id;
        this.reset();
      }
    });

    // Multiplexed pipeline stream: metadata arrives on the same WS as video.
    effect(() => {
      if (!this.multiplexed() || !this.enabled()) {
        return;
      }
      const frame = this.detectionFrame();
      if (!frame) {
        this.reset();
        return;
      }
      const pid = this.connectionId();
      if (pid && frame.pipeline_id && frame.pipeline_id !== pid) {
        return;
      }
      this.onFrame(frame);
    });

    // Legacy second WS — only when not multiplexed.
    combineLatest({
      id: toObservable(this.connectionId),
      multiplexed: toObservable(this.multiplexed),
      enabled: toObservable(this.enabled)
    })
      .pipe(
        switchMap(({ id, multiplexed, enabled }) => {
          this.reset();
          if (!id || !enabled || multiplexed) {
            return EMPTY;
          }
          return this.ws.connectDetections(id).pipe(catchError(() => EMPTY));
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((frame) => this.enqueueMeta(frame));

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

  /**
   * Legacy-WS (WebRTC) path: optionally hold the frame for ``metaDelayMs`` so the
   * box lands at the same wall-clock moment as the latency-delayed WebRTC video.
   * The buffer is drained in ``step()`` (same rAF clock as ``dueAt``).
   */
  private enqueueMeta(frame: BboxOverlayFrame): void {
    const delay = this.metaDelayMs();
    if (delay <= 0) {
      this.onFrame(frame);
      return;
    }
    this.pendingMeta.push({ frame, dueAt: performance.now() + delay });
  }

  private onFrame(frame: BboxOverlayFrame): void {
    if (!frame || typeof frame !== 'object') return;
    const pid = this.connectionId();
    if (pid && frame.pipeline_id && frame.pipeline_id !== pid) return;
    if (frame.w > 0) this.sourceW = frame.w;
    if (frame.h > 0) this.sourceH = frame.h;
    this.baked = !!frame.baked;
    this.hasData.set(true);

    const seen = new Set<number>();
    const fromAi = frame.ai_snapshot !== false;
    for (const b of frame.boxes ?? []) {
      seen.add(b.id);
      this.upsertTarget(b, fromAi);
    }
    // Boxes no longer reported fade out.
    for (const [id, box] of this.boxes) {
      if (!seen.has(id)) box.targetAlpha = 0;
    }
  }

  private upsertTarget(b: BboxOverlayBox, fromAi: boolean): void {
    const tcx = b.x + b.w / 2;
    const tcy = b.y + b.h / 2;
    const now = performance.now();
    const existing = this.boxes.get(b.id);
    if (existing) {
      const dtSec = existing.metaPerf > 0 ? Math.max(0.04, (now - existing.metaPerf) / 1000) : 0.12;
      if (fromAi) {
        const dx = tcx - existing.tcx;
        const dy = tcy - existing.tcy;
        const dw = b.w - existing.tw;
        const dh = b.h - existing.th;
        let velCx = dx / dtSec;
        let velCy = dy / dtSec;
        let velW = dw / dtSec;
        let velH = dh / dtSec;
        if (
          Math.abs(dx) < BboxOverlayComponent.VEL_DEADZONE &&
          Math.abs(dy) < BboxOverlayComponent.VEL_DEADZONE
        ) {
          velCx = 0;
          velCy = 0;
        }
        if (Math.abs(dw) < BboxOverlayComponent.SIZE_DEADZONE) velW = 0;
        if (Math.abs(dh) < BboxOverlayComponent.SIZE_DEADZONE) velH = 0;
        existing.velCx = velCx;
        existing.velCy = velCy;
        existing.velW = velW;
        existing.velH = velH;
      }
      existing.metaPerf = now;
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
        velCx: 0,
        velCy: 0,
        velW: 0,
        velH: 0,
        metaPerf: now,
        stableCount: 1,
        alpha: 0,
        targetAlpha: 1,
        label: b.label ?? '',
        conf: typeof b.conf === 'number' ? b.conf : null,
        color: b.color || '#22d3ee',
        kind: b.kind || 'object',
      });
    }
  }

  /** Predict aim point between AI metadata updates (worker streams clean JPEG only). */
  private aimTarget(box: AnimatedBox): { cx: number; cy: number; w: number; h: number } {
    const elapsed = Math.min(
      BboxOverlayComponent.MAX_EXTRAP_SEC,
      Math.max(0, (performance.now() - box.metaPerf) / 1000),
    );
    return {
      cx: box.tcx + box.velCx * elapsed,
      cy: box.tcy + box.velCy * elapsed,
      w: Math.max(0.01, Math.min(1, box.tw + box.velW * elapsed)),
      h: Math.max(0.01, Math.min(1, box.th + box.velH * elapsed)),
    };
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

    // Release any buffered (delayed) meta frames now due. rAF ``ts`` and the
    // ``performance.now()`` used for ``dueAt`` share one clock.
    while (this.pendingMeta.length && this.pendingMeta[0].dueAt <= ts) {
      this.onFrame(this.pendingMeta.shift()!.frame);
    }

    // Critically-damped lerp toward velocity-predicted aim point.
    const k = 1 - Math.exp(-dt / BboxOverlayComponent.POSITION_TAU);
    const fadeTau = 0.012;
    const showTau = 0.05;

    for (const [id, box] of this.boxes) {
      const aim = this.aimTarget(box);
      box.cx += (aim.cx - box.cx) * k;
      box.cy += (aim.cy - box.cy) * k;
      box.w += (aim.w - box.w) * k;
      box.h += (aim.h - box.h) * k;
      if (Math.abs(aim.cx - box.cx) < BboxOverlayComponent.SNAP_EPS) box.cx = aim.cx;
      if (Math.abs(aim.cy - box.cy) < BboxOverlayComponent.SNAP_EPS) box.cy = aim.cy;
      if (Math.abs(aim.w - box.w) < BboxOverlayComponent.SNAP_EPS) box.w = aim.w;
      if (Math.abs(aim.h - box.h) < BboxOverlayComponent.SNAP_EPS) box.h = aim.h;
      const ka =
        box.targetAlpha === 0
          ? 1 - Math.exp(-dt / fadeTau)
          : 1 - Math.exp(-dt / showTau);
      box.alpha += (box.targetAlpha - box.alpha) * ka;
      if (box.targetAlpha === 0 && box.alpha < 0.04) {
        this.boxes.delete(id);
      }
    }

    this.emitViewPort();
    this.render();
  }

  private emitViewPort(): void {
    if (this.boxes.size === 0) {
      this.targetViewPort.emit(null);
      return;
    }
    
    // Find bounding box of all active boxes
    let minX = 1, minY = 1, maxX = 0, maxY = 0;
    let count = 0;
    for (const box of this.boxes.values()) {
      if (box.alpha < 0.1) continue;
      count++;
      const halfW = box.w / 2;
      const halfH = box.h / 2;
      if (box.cx - halfW < minX) minX = box.cx - halfW;
      if (box.cy - halfH < minY) minY = box.cy - halfH;
      if (box.cx + halfW > maxX) maxX = box.cx + halfW;
      if (box.cy + halfH > maxY) maxY = box.cy + halfH;
    }
    
    if (count === 0) {
      this.targetViewPort.emit(null);
      return;
    }
    
    // Add 15% padding
    const padding = 0.15;
    const w = Math.max(0.01, maxX - minX) * (1 + padding * 2);
    const h = Math.max(0.01, maxY - minY) * (1 + padding * 2);
    
    const cx = (minX + maxX) / 2;
    const cy = (minY + maxY) / 2;
    
    // Max zoom is 2.5x, min zoom is 1x
    const scale = Math.min(2.5, Math.max(1.0, 1.0 / Math.max(w, h)));
    
    this.targetViewPort.emit({ cx, cy, scale });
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

    // Prefer live video bitmap dimensions so letterbox matches the WS canvas exactly.
    const frameW = this.videoFrameW() > 0 ? this.videoFrameW() : this.sourceW;
    const frameH = this.videoFrameH() > 0 ? this.videoFrameH() : this.sourceH;
    if (frameW <= 0 || frameH <= 0) return;

    // object-contain letterbox of the source aspect inside the element box.
    const srcAspect = frameW / frameH;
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

    const lite = this.boxes.size >= BboxOverlayComponent.LITE_BOX_THRESHOLD;
    for (const box of this.boxes.values()) {
      if (box.alpha <= 0.01) continue;
      const x = offX + (box.cx - box.w / 2) * dispW;
      const y = offY + (box.cy - box.h / 2) * dispH;
      const w = box.w * dispW;
      const h = box.h * dispH;
      if (lite) {
        this.drawBoxLite(ctx, x, y, w, h, box);
      } else {
        this.drawBox(ctx, x, y, w, h, box);
      }
    }
    ctx.restore();
  }

  /** Lightweight box: stroke + short label only (no glow / corner brackets). */
  private drawBoxLite(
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
    const radius = Math.min(6, w / 4, h / 4);

    ctx.save();
    ctx.globalAlpha = a;
    ctx.lineWidth = 2;
    ctx.strokeStyle = color;
    ctx.beginPath();
    this.roundRect(ctx, x, y, w, h, radius);
    ctx.stroke();

    const label = this.formatLabel(box);
    if (label && w >= 40) {
      const fontSize = 11;
      ctx.font = `600 ${fontSize}px "Inter", system-ui, sans-serif`;
      ctx.fillStyle = color;
      ctx.textBaseline = 'bottom';
      ctx.fillText(label, x + 2, Math.max(fontSize + 2, y - 2));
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

    // Single rounded outline (no corner brackets — they looked like a second baked box).
    ctx.lineWidth = 2;
    ctx.strokeStyle = color;
    ctx.beginPath();
    this.roundRect(ctx, x, y, w, h, radius);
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
    this.pendingMeta = [];
    this.baked = false;
    this.hasData.set(false);
    this.clearCanvas();
  }

  ngOnDestroy(): void {
    this.stopLoop();
  }
}
