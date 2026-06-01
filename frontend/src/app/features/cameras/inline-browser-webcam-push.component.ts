import {
  Component,
  ElementRef,
  OnDestroy,
  effect,
  inject,
  input,
  signal,
  viewChild,
} from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { BrowserIngestCoordinatorService } from '../../core/services/browser-ingest-coordinator.service';

/**
 * ส่งเฟรมเว็บแคมไป ``/ws/browser-ingest/{feedId}`` — ใช้ฝังในหน้า Face Monitor / Live / พรีวิวกล้อง
 * แทนการไปหน้า ``/app/cameras/ingest/`` เท่านั้น
 *
 * กล้อง browser เดียวกันหลาย pipeline (video wall / live) ใช้ ingest WS เดียวผ่าน coordinator
 */
@Component({
  selector: 'app-inline-browser-webcam-push',
  standalone: true,
  imports: [MatButtonModule, MatIconModule, TranslateModule],
  template: `
    @if (chromeless()) {
      <div class="relative w-full h-full min-h-0 flex flex-col bg-stream-stage">
        @if (error()) {
          <p class="absolute bottom-2 left-2 right-2 z-20 text-xs text-red-400 m-0 px-2 py-1 rounded bg-black/60">
            {{ error()! | translate }}
          </p>
        }
        @if (sharedIngest()) {
          <p
            class="absolute top-2 left-2 right-2 z-20 text-[11px] m-0 px-2 py-1 rounded"
            style="color: var(--text-muted); background: rgba(10, 14, 23, 0.75);"
          >
            {{ 'BROWSER_INGEST.SHARED_FEED' | translate }}
          </p>
        }
        <video #video playsinline muted class="hidden"></video>
        @if (!drawTarget()) {
          <canvas
            #canvas
            class="w-full h-full min-h-0 object-cover select-none bg-stream-stage"
          ></canvas>
        }
      </div>
    } @else {
      <div
        class="rounded-xl ivap-panel"
        [class]="compact() ? 'p-3 space-y-2' : 'p-4 space-y-3'"
        style="border-color: rgba(6, 182, 212, 0.35);"
      >
        <div class="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between sm:gap-3">
          <div class="flex items-start gap-2 min-w-0 flex-1">
            <mat-icon class="!text-cyan-400 shrink-0" [class]="compact() ? '!text-lg' : '!text-xl'">
              videocam
            </mat-icon>
            <p class="text-xs m-0 leading-relaxed min-w-0" style="color: var(--text-secondary);">
              {{ 'BROWSER_INGEST.INLINE_HINT' | translate }}
            </p>
          </div>
          <div class="flex flex-wrap gap-2 shrink-0">
            @if (!running()) {
              <button
                mat-flat-button
                type="button"
                class="!rounded-lg"
                (click)="start()"
                [disabled]="starting() || !feedId().trim()"
              >
                <mat-icon class="!text-base mr-1 align-middle">play_arrow</mat-icon>
                {{ 'BROWSER_INGEST.START' | translate }}
              </button>
            } @else {
              <button mat-stroked-button type="button" class="!rounded-lg" (click)="stop()">
                <mat-icon class="!text-base mr-1 align-middle">stop</mat-icon>
                {{ 'BROWSER_INGEST.STOP' | translate }}
              </button>
            }
          </div>
        </div>
        @if (httpsHint()) {
          <p class="text-[11px] rounded-lg p-2 border border-amber-800/40 m-0" style="color: var(--text-muted);">
            {{ 'BROWSER_INGEST.NEED_HTTPS' | translate }}
          </p>
        }
        @if (sharedIngest()) {
          <p class="text-[11px] m-0" style="color: var(--text-muted);">
            {{ 'BROWSER_INGEST.SHARED_FEED' | translate }}
          </p>
        }
        @if (error()) {
          <p class="text-xs text-red-400 m-0">{{ error()! | translate }}</p>
        }
        <video #video playsinline muted class="hidden"></video>
        @if (!drawTarget()) {
          <canvas
            #canvas
            class="w-full rounded-lg border bg-surface-inset"
            style="border-color: var(--border-color);"
            [class.max-h-36]="compact()"
            [class.max-h-48]="!compact()"
          ></canvas>
        }
      </div>
    }
  `,
})
export class InlineBrowserWebcamPushComponent implements OnDestroy {
  private ingestCoordinator = inject(BrowserIngestCoordinatorService);

  feedId = input<string>('');
  autoStart = input(false);
  compact = input(true);
  chromeless = input(false);
  drawTarget = input<HTMLCanvasElement | null>(null);
  targetFps = input(15);

  videoRef = viewChild<ElementRef<HTMLVideoElement>>('video');
  canvasRef = viewChild<ElementRef<HTMLCanvasElement>>('canvas');

  running = signal(false);
  starting = signal(false);
  error = signal<string | null>(null);
  /** กล้อง feed นี้มี ingest owner อื่นในหน้าเดียวกัน (video wall หลายช่อง) */
  sharedIngest = signal(false);
  httpsHint = signal(
    typeof globalThis.location !== 'undefined' &&
      globalThis.location.protocol !== 'https:' &&
      !['localhost', '127.0.0.1'].includes(globalThis.location.hostname),
  );

  private isOwner = false;
  private joinedFeedId = '';

  constructor() {
    effect((onCleanup) => {
      const id = this.feedId().trim();
      const auto = this.autoStart();
      const target = this.drawTarget();
      onCleanup(() => this.stop());
      if (!id || !auto) return;
      if (!target && !this.canvasRef()?.nativeElement) {
        return;
      }
      const timer = setTimeout(() => void this.start(), 0);
      onCleanup(() => clearTimeout(timer));
    });
  }

  ngOnDestroy(): void {
    this.stop();
  }

  async start(): Promise<void> {
    const id = this.feedId().trim();
    if (!id) return;
    this.error.set(null);
    this.starting.set(true);

    const canvas = this.drawTarget() ?? this.canvasRef()?.nativeElement ?? null;
    if (!canvas) {
      this.starting.set(false);
      this.error.set('Internal error');
      return;
    }

    this.isOwner = this.ingestCoordinator.acquire(id, canvas, this.targetFps());
    this.joinedFeedId = id;
    this.sharedIngest.set(!this.isOwner && this.ingestCoordinator.hasSession(id));

    try {
      if (this.isOwner) {
        await this.ingestCoordinator.start(id);
      }
      this.running.set(
        this.ingestCoordinator.isActive(id) || (!this.isOwner && this.ingestCoordinator.hasSession(id)),
      );
    } catch (e) {
      if (this.isOwner) {
        this.ingestCoordinator.release(id);
        this.joinedFeedId = '';
        this.isOwner = false;
      }
      const msg =
        typeof e === 'object' && e !== null && 'message' in e
          ? String((e as Error).message)
          : 'BROWSER_INGEST.CAMERA_DENIED';
      this.error.set(msg.startsWith('BROWSER_') ? msg : 'BROWSER_INGEST.CAMERA_DENIED');
      this.running.set(false);
    } finally {
      this.starting.set(false);
    }
  }

  stop(): void {
    const id = this.joinedFeedId.trim() || this.feedId().trim();
    if (id) {
      this.ingestCoordinator.release(id);
    }
    this.joinedFeedId = '';
    this.isOwner = false;
    this.sharedIngest.set(false);
    this.running.set(false);
  }

  /** จับภาพจาก canvas ปัจจุบัน (ใช้เป็น preview snapshot บนการ์ด) */
  async captureFrame(): Promise<Blob | null> {
    const canvas = this.drawTarget() ?? this.canvasRef()?.nativeElement ?? null;
    if (!canvas || canvas.width <= 0 || canvas.height <= 0) {
      return null;
    }
    return new Promise((resolve) => canvas.toBlob((b) => resolve(b), 'image/jpeg', 0.88));
  }
}
