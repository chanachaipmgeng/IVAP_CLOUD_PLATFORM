import {
  afterNextRender,
  Component,
  computed,
  inject,
  input,
  OnDestroy,
  signal,
  ViewChild,
  ElementRef,
} from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { ToastrService } from 'ngx-toastr';
import { Subscription } from 'rxjs';
import { CameraService } from '../../core/services/camera.service';
import { WebSocketService } from '../../core/services/websocket.service';

type PreviewUi = 'prompt' | 'spinner' | 'live';

/** ทดสอบพรีวิวสตรีม (Worker + WS) — ใช้ใน Camera dialog และ Preview dialog */
@Component({
  selector: 'app-camera-stream-preview',
  standalone: true,
  imports: [MatButtonModule, MatIconModule, MatProgressSpinnerModule],
  template: `
    <div class="rounded-xl overflow-hidden cyber-border" style="border-color: var(--border-color); background: var(--bg-card);">
      <div class="px-3 pt-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <p class="text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">
            {{ sectionTitle() }}
          </p>
          <p class="text-[11px] mt-0.5" style="color: var(--text-muted);">
            Worker อ่านสตรีม → ภาพส่งทาง WebSocket (ไม่ต้องมี Pipeline)
          </p>
        </div>
        @if (previewUi() === 'live') {
          <span class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-medium status-live">
            <mat-icon class="!text-sm !w-3.5 !h-3.5" style="color: var(--accent-green);">check_circle</mat-icon>
            เชื่อมต่อได้ · กำลังพรีวิว
          </span>
        }
        @if (previewUi() === 'spinner') {
          <span class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-medium"
                style="background: rgba(6,182,212,0.12); color: var(--accent-cyan);">
            <mat-icon class="!text-sm !w-3.5 !h-3.5 animate-spin">sync</mat-icon>
            กำลังเชื่อมต่อ…
          </span>
        }
      </div>

      <div class="aspect-video bg-black flex items-center justify-center relative mx-3 mb-3 rounded-lg overflow-hidden min-h-[200px]">
        @if (isBrowserProtocol()) {
          <div class="text-center px-4 py-8 max-w-md">
            <mat-icon class="!text-4xl !w-10 !h-10 mb-2" style="color: var(--accent-cyan);">travel_explore</mat-icon>
            <p class="text-xs leading-relaxed" style="color: var(--text-muted);">
              กล้องโหมดเบราว์เซอร์ไม่มีสตรีม RTSP — Worker ใช้ OpenCV เปิด URL ไม่ได้
            </p>
            <p class="text-[11px] mt-2 leading-relaxed" style="color: var(--text-secondary);">
              เปิดหน้า <strong class="text-cyan-400">ingest</strong> ขณะล็อกอิน อนุญาตกล้อง แล้วสตาร์ทไปป์ไลน์ของกล้องนี้เพื่อดูภาพสด
            </p>
          </div>
        } @else {
          @switch (previewUi()) {
            @case ('live') {
              <canvas #streamCanvas class="w-full h-full object-contain"></canvas>
              <div class="absolute top-2 left-2 flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-medium"
                   style="background: rgba(239,68,68,0.85); color: white;">
                <span class="w-1.5 h-1.5 rounded-full bg-white animate-pulse"></span> LIVE
              </div>
            }
            @case ('spinner') {
              <div class="flex flex-col items-center gap-3 px-6 py-10">
                <mat-spinner diameter="44" />
                <p class="text-xs text-center" style="color: var(--text-muted);">
                  กำลังขอ session และรอเฟรมแรกจาก Worker…<br />
                  <span class="text-[10px] opacity-90">(ถ้าเกิน 15 วินาทีไม่มีภาพ จะหยุดอัตโนมัติ)</span>
                </p>
              </div>
            }
            @default {
              <div class="text-center px-4 py-8">
                <mat-icon class="!text-4xl !w-10 !h-10 mb-1" style="color: var(--text-muted);">videocam_off</mat-icon>
                <p class="text-xs" style="color: var(--text-muted);">
                  {{ autoStartPreview() ? 'กำลังเริ่มพรีวิว…' : 'กดปุ่มด้านล่างเพื่อทดสอบการเชื่อมต่อและพรีวิว' }}
                </p>
              </div>
            }
          }
        }
      </div>
      @if (!isBrowserProtocol()) {
        <div class="flex flex-wrap gap-2 px-3 pb-3">
          @if (previewRunning()) {
            <button mat-stroked-button type="button" class="!rounded-lg" (click)="togglePreview()"
                    [disabled]="!streamUrl().trim()">
              <mat-icon class="!text-lg mr-1 align-middle">stop</mat-icon>
              <span class="align-middle">หยุดทดสอบ</span>
            </button>
          } @else {
            <button mat-stroked-button type="button" class="!rounded-lg" (click)="togglePreview()"
                    [disabled]="startDisabled()">
              <mat-icon class="!text-lg mr-1 align-middle">play_arrow</mat-icon>
              <span class="align-middle">ทดสอบเชื่อมต่อและพรีวิว</span>
            </button>
          }
        </div>
      }
    </div>
  `,
})
export class CameraStreamPreviewComponent implements OnDestroy {
  private cameraService = inject(CameraService);
  private wsService = inject(WebSocketService);
  private toastr = inject(ToastrService);

  /** URL ปัจจุบันที่จะพรีวิว */
  streamUrl = input<string>('');
  protocol = input<string>('rtsp');
  /** ส่งให้ API preview/start (บังคับสำหรับ superadmin) */
  companyId = input<string | undefined>(undefined);
  sectionTitle = input<string>('ทดสอบการเชื่อมต่อและพรีวิว');
  /** จากรายการกล้อง / dialog พรีวิว — เริ่ม session ทันทีโดยไม่ต้องกดปุ่มรอง */
  autoStartPreview = input(false);

  @ViewChild('streamCanvas') streamCanvas?: ElementRef<HTMLCanvasElement>;

  /** พรีวิว Worker ใช้ OpenCV กับ URL จริง — ไม่รองรับ protocol browser */
  isBrowserProtocol = computed(() => this.protocol().toLowerCase() === 'browser');

  previewUi = signal<PreviewUi>('prompt');
  previewRunning = computed(() => {
    const u = this.previewUi();
    return u === 'spinner' || u === 'live';
  });
  startDisabled = computed(
    () =>
      this.isBrowserProtocol() ||
      this.previewUi() === 'spinner' ||
      !this.streamUrl().trim(),
  );

  private previewSessionId: string | null = null;
  private previewSub?: Subscription;
  private firstFrameTimer?: ReturnType<typeof setTimeout>;
  private static readonly FIRST_FRAME_MS = 15_000;

  constructor() {
    afterNextRender(() => {
      if (!this.autoStartPreview()) return;
      if (this.isBrowserProtocol() || !this.streamUrl().trim()) return;
      queueMicrotask(() => {
        if (!this.previewRunning()) {
          this.togglePreview();
        }
      });
    });
  }

  ngOnDestroy(): void {
    this.stopPreviewAndWs(true);
  }

  /** เรียกจาก parent ก่อนปิด dialog ฯลฯ */
  stop(): void {
    this.stopPreviewAndWs(true);
  }

  togglePreview(): void {
    if (this.previewRunning()) {
      this.stopPreviewAndWs(true);
      return;
    }
    if (this.isBrowserProtocol()) {
      return;
    }
    const su = this.streamUrl().trim();
    if (!su) {
      this.toastr.warning('กรอก Stream URL ก่อน');
      return;
    }
    this.previewUi.set('spinner');
    this.cameraService
      .startPreview({ stream_url: su, protocol: this.protocol() }, this.companyId())
      .subscribe({
        next: (res: { preview_session_id: string }) => {
          this.previewSessionId = res.preview_session_id;
          this.clearFirstFrameTimer();
          this.firstFrameTimer = setTimeout(
            () => this.onFirstFrameTimeout(),
            CameraStreamPreviewComponent.FIRST_FRAME_MS,
          );

          this.previewSub?.unsubscribe();
          this.previewSub = this.wsService.connectCameraPreview(res.preview_session_id).subscribe({
            next: (blob: Blob) => {
              const wasSpinner = this.previewUi() === 'spinner';
              if (wasSpinner) {
                this.clearFirstFrameTimer();
                this.toastr.success('เชื่อมต่อสตรีมได้ กำลังแสดงพรีวิว');
              }
              this.previewUi.set('live');
              const u = URL.createObjectURL(blob);
              const img = new Image();
              img.onload = () => {
                const canvas = this.streamCanvas?.nativeElement;
                if (canvas) {
                  const ctx = canvas.getContext('2d');
                  if (canvas.width !== img.width) canvas.width = img.width;
                  if (canvas.height !== img.height) canvas.height = img.height;
                  ctx?.drawImage(img, 0, 0);
                }
                URL.revokeObjectURL(u);
              };
              img.onerror = () => URL.revokeObjectURL(u);
              img.src = u;
            },
            error: () => {
              this.clearFirstFrameTimer();
              this.toastr.error('WebSocket พรีวิวล้มเหลว — ตรวจสอบ API / token / Worker');
              this.stopPreviewAndWs(true);
            },
          });
        },
        error: (err: { error?: { detail?: string } }) => {
          this.clearFirstFrameTimer();
          this.previewUi.set('prompt');
          this.toastr.error(err.error?.detail || 'ไม่สามารถเริ่ม session ดูตัวอย่างได้');
        },
      });
  }

  private onFirstFrameTimeout(): void {
    if (this.previewUi() !== 'spinner') return;
    this.toastr.warning(
      'ไม่ได้รับภาพภายใน 15 วินาที — สตรีมอาจเปิดไม่ได้หรือ Worker ไม่ได้รัน',
      'พรีวิว',
    );
    this.stopPreviewAndWs(true);
  }

  private clearFirstFrameTimer(): void {
    if (this.firstFrameTimer !== undefined) {
      clearTimeout(this.firstFrameTimer);
      this.firstFrameTimer = undefined;
    }
  }

  private stopPreviewAndWs(callStopApi: boolean): void {
    this.clearFirstFrameTimer();
    this.previewSub?.unsubscribe();
    this.previewSub = undefined;
    const sid = this.previewSessionId;
    this.previewUi.set('prompt');
    this.previewSessionId = null;
    if (callStopApi && sid) {
      this.cameraService.stopPreview(sid, this.companyId()).subscribe({ error: () => {} });
    }
  }
}
