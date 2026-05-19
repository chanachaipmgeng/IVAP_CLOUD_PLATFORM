import {
  Component,
  DestroyRef,
  HostListener,
  inject,
  OnInit,
  signal,
  computed,
  ViewChild,
} from '@angular/core';
import { CommonModule, DatePipe } from '@angular/common';
import { ReactiveFormsModule, FormBuilder } from '@angular/forms';
import { MatCardModule } from '@angular/material/card';
import { MatIconModule } from '@angular/material/icon';
import { MatButtonModule } from '@angular/material/button';
import { MatSelectModule } from '@angular/material/select';
import { MatDatepickerModule } from '@angular/material/datepicker';
import { MatNativeDateModule } from '@angular/material/core';
import { MatListModule } from '@angular/material/list';
import { MatInputModule } from '@angular/material/input';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { RouterLink } from '@angular/router';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { debounceTime, distinctUntilChanged } from 'rxjs/operators';

import { CameraService, RecordingChunk } from '../../core/services/camera.service';
import { EventService } from '../../core/services/event.service';
import { TokenService } from '../../core/services/token.service';
import { CameraResponse } from '../../core/models';
import { MediaStreamKind } from '../../core/models/media-stream-kind';
import { MediaPlayerComponent } from '../../shared/components/media-player/media-player.component';
import { resolveApiMediaUrl } from '../../core/utils/api-media-url';
import { PlaybackShortcutsDialogComponent } from './playback-shortcuts-dialog.component';
import { AIStudioService } from '../../core/services/ai-studio.service';
import { DatasetResponse } from '../../core/models';

@Component({
  selector: 'app-playback',
  standalone: true,
  imports: [
    CommonModule,
    ReactiveFormsModule,
    MatCardModule,
    MatIconModule,
    MatButtonModule,
    MatSelectModule,
    MatDatepickerModule,
    MatNativeDateModule,
    MatListModule,
    MatInputModule,
    MatProgressSpinnerModule,
    MatPaginatorModule,
    MatTooltipModule,
    RouterLink,
    TranslateModule,
    MediaPlayerComponent,
  ],
  providers: [DatePipe],
  templateUrl: './playback.component.html',
  styles: [
    `
      .chunk-item {
        cursor: pointer;
        transition: all 0.2s;
      }
      .chunk-item:hover {
        background: rgba(59, 130, 246, 0.1);
      }
      .chunk-item.active {
        background: rgba(59, 130, 246, 0.2);
        border-left: 3px solid var(--accent-blue);
      }
    `,
  ],
})
export class PlaybackComponent implements OnInit {
  @ViewChild('videoSurface') videoSurface?: MediaPlayerComponent;

  readonly playbackStreamKinds = [MediaStreamKind.Html5Recording];
  readonly defaultRecordingsPageSize = 25;
  recordingsPageSize = signal(25);

  private fb = inject(FormBuilder);
  private destroyRef = inject(DestroyRef);
  private cameraService = inject(CameraService);
  private eventService = inject(EventService);
  private tokenService = inject(TokenService);
  private toastr = inject(ToastrService);
  private studio = inject(AIStudioService);
  private datePipe = inject(DatePipe);
  private translate = inject(TranslateService);
  private dialog = inject(MatDialog);

  cameras = signal<CameraResponse[]>([]);
  chunks = signal<RecordingChunk[]>([]);
  recordingsTotal = signal(0);
  recordingsSkip = signal(0);
  loading = signal(false);
  recordingsLoadError = signal(false);
  videoError = signal(false);
  videoLoading = signal(false);
  playbackCurrentSec = signal(0);
  playbackDurationSec = signal(0);
  seekDragging = signal(false);
  /** CSS linear-gradient under the seek bar (event density for current clip window). */
  heatmapGradient = signal('transparent');

  /** Hover preview on seek bar (JPEG data URL + fixed position). */
  seekPreview = signal<{
    visible: boolean;
    left: number;
    top: number;
    src: string | null;
  }>({ visible: false, left: 0, top: 0, src: null });

  private seekPreviewGen = 0;
  private seekPreviewTimer: ReturnType<typeof setTimeout> | null = null;

  /** true เมื่อ auto-play next clip ถูก enable */
  autoPlayNext = signal(true);

  /** Playback speed rate */
  playbackSpeed = signal(1);
  readonly speedOptions = [0.25, 0.5, 0.75, 1, 1.25, 1.5, 2];

  selectedChunk = signal<RecordingChunk | null>(null);

  selectedCameraName = computed(() => {
    const cameraId = this.filterForm.value.cameraId;
    if (!cameraId) return 'Camera';
    return this.cameras().find((c) => c.id === cameraId)?.name ?? 'Camera';
  });

  /** URL สำหรับ <video> — ใช้ logic เดียวกับหน้า events (proxy / same-origin) */
  resolvedVideoUrl = computed(() => {
    const chunk = this.selectedChunk();
    if (!chunk?.path) return null;
    return resolveApiMediaUrl(chunk.path);
  });

  /** index ของ selectedChunk ใน chunks list (ใช้สำหรับ prev/next nav) */
  currentChunkIndex = computed(() => {
    const cur = this.selectedChunk();
    if (!cur) return -1;
    return this.chunks().findIndex((c) => c.path === cur.path);
  });

  /** มี clip ถัดไปหรือไม่ */
  hasNextChunk = computed(() => {
    const idx = this.currentChunkIndex();
    return idx >= 0 && idx < this.chunks().length - 1;
  });

  /** มี clip ก่อนหน้าหรือไม่ */
  hasPrevChunk = computed(() => this.currentChunkIndex() > 0);

  /** Query ไปหน้า events ให้ตรงกับช่วงวันที่ในปฏิทินเครื่อง */
  eventsQueryParams = computed(() => {
    const date = this.filterForm.value.date as Date | null | undefined;
    const cam = this.filterForm.value.cameraId;
    if (!date || !cam) return null;
    const start = new Date(date.getFullYear(), date.getMonth(), date.getDate(), 0, 0, 0, 0);
    const end = new Date(date.getFullYear(), date.getMonth(), date.getDate() + 1, 0, 0, 0, 0);
    return {
      camera_id: cam,
      start_date: start.toISOString(),
      end_date: end.toISOString(),
    };
  });

  filterForm = this.fb.group({
    cameraId: [''],
    date: [new Date()],
  });

  ngOnInit(): void {
    const companyId = this.tokenService.getCompanyId() ?? undefined;
    this.cameraService.list(companyId).subscribe({
      next: (cams) => {
        this.cameras.set(cams);
        if (cams.length > 0) {
          this.filterForm.patchValue({ cameraId: cams[0].id }, { emitEvent: false });
          this.recordingsSkip.set(0);
          this.loadRecordings();
        }
      },
      error: () => this.toastr.error(this.translate.instant('TOAST.CAMERA_LOAD_FAIL')),
    });

    this.filterForm.valueChanges
      .pipe(
        debounceTime(300),
        distinctUntilChanged(
          (a, b) =>
            a.cameraId === b.cameraId &&
            a.date?.toDateString() === b.date?.toDateString(),
        ),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe(() => {
        this.recordingsSkip.set(0);
        this.recordingsPageSize.set(this.defaultRecordingsPageSize);
        this.loadRecordings();
      });
  }

  // ─────────────────────────────────────────────────────────────────────────
  // Keyboard Shortcuts
  // ─────────────────────────────────────────────────────────────────────────

  /**
   * Global keyboard shortcuts สำหรับ Playback:
   * - **Space** — play / pause
   * - **← / →** — skip -10s / +10s
   * - **F** — toggle fullscreen
   * - **M** — toggle mute
   * - **N** — play next clip
   * - **P** — play previous clip
   */
  @HostListener('document:keydown', ['$event'])
  onKeyDown(event: KeyboardEvent): void {
    const target = event.target as HTMLElement;
    // ไม่ intercept เมื่อพิมพ์ใน input/textarea/select
    if (['INPUT', 'TEXTAREA', 'SELECT', 'MAT-SELECT'].includes(target.tagName)) return;

    switch (event.key) {
      case ' ':
      case 'Spacebar':
        event.preventDefault();
        this.togglePlayPause();
        break;

      case 'ArrowLeft':
        event.preventDefault();
        this.skipPlaybackSec(-10);
        this.toastr.info('-10s', '', { timeOut: 800, positionClass: 'toast-bottom-center', toastClass: 'toast-mini' });
        break;

      case 'ArrowRight':
        event.preventDefault();
        this.skipPlaybackSec(10);
        this.toastr.info('+10s', '', { timeOut: 800, positionClass: 'toast-bottom-center', toastClass: 'toast-mini' });
        break;

      case 'f':
      case 'F':
        event.preventDefault();
        this.toggleFullscreen();
        break;

      case 'm':
      case 'M':
        event.preventDefault();
        this.toggleMute();
        break;

      case 'n':
      case 'N':
        event.preventDefault();
        this.playNextChunk();
        break;

      case 'p':
      case 'P':
        event.preventDefault();
        this.playPrevChunk();
        break;

      case '[':
        event.preventDefault();
        this.cycleSpeed(-1);
        break;

      case ']':
        event.preventDefault();
        this.cycleSpeed(1);
        break;

      case '?':
        event.preventDefault();
        this.openShortcutsDialog();
        break;
    }
  }

  openShortcutsDialog(): void {
    this.dialog.open(PlaybackShortcutsDialogComponent, {
      panelClass: 'app-standard-dialog-pane',
      width: 'min(380px, 92vw)',
      autoFocus: 'first-heading',
    });
  }

  // ─────────────────────────────────────────────────────────────────────────
  // Playback Controls
  // ─────────────────────────────────────────────────────────────────────────

  togglePlayPause(): void {
    const v = this.videoEl();
    if (!v) return;
    if (v.paused) {
      v.play();
    } else {
      v.pause();
    }
  }

  setPlaybackSpeed(rate: number): void {
    this.playbackSpeed.set(rate);
    const v = this.videoEl();
    if (v) v.playbackRate = rate;
  }

  cycleSpeed(direction: 1 | -1): void {
    const current = this.playbackSpeed();
    const idx = this.speedOptions.indexOf(current);
    const nextIdx = Math.max(0, Math.min(this.speedOptions.length - 1, idx + direction));
    this.setPlaybackSpeed(this.speedOptions[nextIdx]);
  }

  toggleMute(): void {
    const v = this.videoEl();
    if (!v) return;
    v.muted = !v.muted;
  }

  toggleFullscreen(): void {
    const v = this.videoEl();
    if (!v) return;
    const parent = v.closest('.video-wrapper') ?? v;
    if (!document.fullscreenElement) {
      parent.requestFullscreen().catch(() => {
        // fallback: fullscreen บน video element โดยตรง
        v.requestFullscreen?.().catch(() => {});
      });
    } else {
      document.exitFullscreen();
    }
  }

  /** เล่น clip ถัดไปในรายการ */
  playNextChunk(): void {
    const idx = this.currentChunkIndex();
    const list = this.chunks();
    if (idx >= 0 && idx < list.length - 1) {
      this.selectChunk(list[idx + 1]);
    }
  }

  /** เล่น clip ก่อนหน้าในรายการ */
  playPrevChunk(): void {
    const idx = this.currentChunkIndex();
    const list = this.chunks();
    if (idx > 0) {
      this.selectChunk(list[idx - 1]);
    }
  }

  // ─────────────────────────────────────────────────────────────────────────
  // Auto-play Next
  // ─────────────────────────────────────────────────────────────────────────

  onVideoEnded(): void {
    if (this.autoPlayNext() && this.hasNextChunk()) {
      this.playNextChunk();
    }
  }

  toggleAutoPlayNext(): void {
    this.autoPlayNext.update((v) => !v);
  }

  // ─────────────────────────────────────────────────────────────────────────
  // Data Loading
  // ─────────────────────────────────────────────────────────────────────────

  loadRecordings(): void {
    const vals = this.filterForm.value;
    if (!vals.cameraId || !vals.date) {
      this.chunks.set([]);
      this.recordingsTotal.set(0);
      return;
    }

    const companyId = this.tokenService.getCompanyId() ?? undefined;
    const dateStr = this.datePipe.transform(vals.date, 'yyyy-MM-dd')!;
    const d = vals.date as Date;
    const start = new Date(d.getFullYear(), d.getMonth(), d.getDate(), 0, 0, 0, 0);
    const end = new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1, 0, 0, 0, 0);

    this.loading.set(true);
    this.recordingsLoadError.set(false);
    const preservePath = this.selectedChunk()?.path;
    this.chunks.set([]);
    this.selectedChunk.set(null);
    this.videoError.set(false);

    this.cameraService
      .getRecordings(vals.cameraId, dateStr, companyId, {
        startDateISO: start.toISOString(),
        endDateISO: end.toISOString(),
        skip: this.recordingsSkip(),
        limit: this.recordingsPageSize(),
      })
      .subscribe({
        next: (res) => {
          this.chunks.set(res.items);
          this.recordingsTotal.set(res.total);
          this.loading.set(false);
          if (!res.items.length) {
            this.selectedChunk.set(null);
            return;
          }
          const match = preservePath ? res.items.find((i) => i.path === preservePath) : undefined;
          this.selectedChunk.set(match ?? res.items[0]);
        },
        error: () => {
          this.toastr.error(this.translate.instant('TOAST.RECORDING_LOAD_FAIL'));
          this.recordingsLoadError.set(true);
          this.loading.set(false);
          this.chunks.set([]);
          this.recordingsTotal.set(0);
          this.selectedChunk.set(null);
        },
      });
  }

  onRecordingsPage(ev: PageEvent): void {
    if (ev.pageSize !== this.recordingsPageSize()) {
      this.recordingsPageSize.set(ev.pageSize);
      this.recordingsSkip.set(0);
    } else {
      this.recordingsSkip.set(ev.pageIndex * ev.pageSize);
    }
    this.loadRecordings();
  }

  recordingsPageIndex(): number {
    const ps = this.recordingsPageSize();
    return ps ? Math.floor(this.recordingsSkip() / ps) : 0;
  }

  isChunkSelected(chunk: RecordingChunk): boolean {
    const s = this.selectedChunk();
    return !!s && s.path === chunk.path;
  }

  selectChunk(chunk: RecordingChunk): void {
    this.selectedChunk.set(chunk);
    this.videoError.set(false);
    this.videoLoading.set(true);
    this.seekDragging.set(false);
    this.playbackCurrentSec.set(0);
    this.playbackDurationSec.set(0);
    this.heatmapGradient.set('transparent');
  }

  // ─────────────────────────────────────────────────────────────────────────
  // Video Events
  // ─────────────────────────────────────────────────────────────────────────

  onVideoLoadStart(): void {
    this.videoLoading.set(true);
    this.videoError.set(false);
  }

  onVideoCanPlay(): void {
    this.videoLoading.set(false);
  }

  onVideoError(): void {
    this.videoLoading.set(false);
    this.videoError.set(true);
  }

  private videoEl(): HTMLVideoElement | null {
    return this.videoSurface?.nativeVideo() ?? null;
  }

  /**
   * Phase 2.6 — Save the **current frame** of the playback video as a
   * training image. Captures via off-screen canvas → Blob → multipart upload
   * to the dataset's ``/images`` endpoint. Requires the video element to be
   * paused / available so ``drawImage`` has valid bitmap data.
   */
  saveCurrentFrameToDataset(): void {
    const v = this.videoEl();
    if (!v || v.videoWidth === 0 || v.videoHeight === 0) {
      this.toastr.warning(this.translate.instant('PLAYBACK.SAVE_FRAME_NO_VIDEO'));
      return;
    }
    const canvas = document.createElement('canvas');
    canvas.width = v.videoWidth;
    canvas.height = v.videoHeight;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    try {
      ctx.drawImage(v, 0, 0, canvas.width, canvas.height);
    } catch {
      this.toastr.warning(this.translate.instant('PLAYBACK.SAVE_FRAME_CORS'));
      return;
    }
    canvas.toBlob((blob) => {
      if (!blob) {
        this.toastr.error(this.translate.instant('PLAYBACK.SAVE_FRAME_FAIL'));
        return;
      }
      // Frame is a client-side Blob — we can't reuse the shared dataset dialog
      // (which posts a server-side path). Instead open a tiny picker (reuse
      // the list-datasets call) and then ``uploadImages`` directly.
      this.studio.listDatasets().subscribe({
        next: (rows: DatasetResponse[]) => {
          if (rows.length === 0) {
            this.toastr.warning(this.translate.instant('PLAYBACK.SAVE_FRAME_NO_DATASET'));
            return;
          }
          // For now: upload to the first dataset and toast — keep this UX
          // simple. A proper picker dialog can be wired up in Phase 4.
          const file = new File([blob], `playback_${Date.now()}.jpg`, { type: 'image/jpeg' });
          this.studio.uploadImages(rows[0].id, [file]).subscribe({
            next: () =>
              this.toastr.success(
                this.translate.instant('PLAYBACK.SAVE_FRAME_OK', { name: rows[0].name }),
              ),
            error: (err) =>
              this.toastr.error(err?.error?.detail ?? this.translate.instant('TOAST.ERROR')),
          });
        },
        error: (err) =>
          this.toastr.error(err?.error?.detail ?? this.translate.instant('TOAST.ERROR')),
      });
    }, 'image/jpeg', 0.95);
  }

  onVideoTimeUpdate(): void {
    if (this.seekDragging()) return;
    const v = this.videoEl();
    if (!v) return;
    this.playbackCurrentSec.set(v.currentTime);
  }

  onVideoLoadedMetadata(): void {
    const v = this.videoEl();
    if (!v) return;
    const d = v.duration;
    this.playbackDurationSec.set(Number.isFinite(d) ? d : 0);
    this._loadSeekHeatmap();
  }

  /** Map same-day events into seek-bar buckets for the current clip duration. */
  private _loadSeekHeatmap(): void {
    const chunk = this.selectedChunk();
    const camId = this.filterForm.value.cameraId;
    const dateVal = this.filterForm.value.date as Date | null | undefined;
    const dur = this.playbackDurationSec();
    if (!chunk || !camId || !dateVal || !Number.isFinite(dur) || dur < 1) {
      this.heatmapGradient.set('transparent');
      return;
    }
    const clipStartMs = new Date(chunk.created_at || chunk.start_time).getTime();
    if (!Number.isFinite(clipStartMs)) {
      this.heatmapGradient.set('transparent');
      return;
    }
    const clipEndMs = clipStartMs + dur * 1000;
    const start = new Date(dateVal.getFullYear(), dateVal.getMonth(), dateVal.getDate(), 0, 0, 0, 0);
    const end = new Date(dateVal.getFullYear(), dateVal.getMonth(), dateVal.getDate() + 1, 0, 0, 0, 0);

    this.eventService
      .list({
        camera_id: camId,
        start_date: start.toISOString(),
        end_date: end.toISOString(),
        skip: 0,
        limit: 500,
      })
      .subscribe({
        next: (res) => {
          const span = clipEndMs - clipStartMs;
          if (span <= 0) {
            this.heatmapGradient.set('transparent');
            return;
          }
          const n = Math.min(96, Math.max(24, Math.ceil(dur)));
          const buckets = new Array<number>(n).fill(0);
          for (const ev of res.items) {
            const t = new Date(ev.created_at).getTime();
            if (!Number.isFinite(t) || t < clipStartMs || t > clipEndMs) continue;
            const idx = Math.min(n - 1, Math.floor(((t - clipStartMs) / span) * n));
            buckets[idx] += 1;
          }
          const max = Math.max(1, ...buckets);
          const parts: string[] = [];
          for (let i = 0; i < n; i++) {
            const c = buckets[i];
            const p0 = (i / n) * 100;
            const p1 = ((i + 1) / n) * 100;
            const alpha = 0.08 + 0.72 * (c / max);
            parts.push(`rgba(239,68,68,${alpha.toFixed(3)}) ${p0}% ${p1}%`);
          }
          this.heatmapGradient.set(`linear-gradient(to right, ${parts.join(', ')})`);
        },
        error: () => this.heatmapGradient.set('transparent'),
      });
  }

  onSeekPointerDown(): void {
    this.seekDragging.set(true);
  }

  onSeekPointerUp(): void {
    this.seekDragging.set(false);
  }

  onSeekInput(ev: Event): void {
    const input = ev.target as HTMLInputElement;
    const t = Number(input.value);
    const v = this.videoEl();
    if (v && Number.isFinite(t)) {
      v.currentTime = t;
      this.playbackCurrentSec.set(t);
    }
  }

  onSeekTrackMove(ev: MouseEvent): void {
    const track = ev.currentTarget as HTMLElement;
    const rect = track.getBoundingClientRect();
    const x = ev.clientX - rect.left;
    const ratio = rect.width > 0 ? Math.max(0, Math.min(1, x / rect.width)) : 0;
    const dur = this.playbackDurationSec();
    if (dur < 0.5) return;
    const t = ratio * dur;
    const popLeft = Math.min(window.innerWidth - 100, Math.max(80, ev.clientX));
    const popTop = Math.max(8, ev.clientY - 120);
    this.seekPreview.update((s) => ({
      ...s,
      visible: true,
      left: popLeft,
      top: popTop,
    }));
    const gen = ++this.seekPreviewGen;
    if (this.seekPreviewTimer) clearTimeout(this.seekPreviewTimer);
    this.seekPreviewTimer = setTimeout(() => this.captureSeekPreviewFrame(t, gen), 110);
  }

  onSeekTrackLeave(): void {
    if (this.seekPreviewTimer) {
      clearTimeout(this.seekPreviewTimer);
      this.seekPreviewTimer = null;
    }
    this.seekPreviewGen += 1;
    this.seekPreview.set({ visible: false, left: 0, top: 0, src: null });
  }

  private captureSeekPreviewFrame(time: number, gen: number): void {
    const v = this.videoEl();
    if (!v || gen !== this.seekPreviewGen || v.readyState < 2) return;
    const wasPaused = v.paused;
    const restore = v.currentTime;
    v.pause();
    v.currentTime = time;
    const onSeeked = () => {
      v.removeEventListener('seeked', onSeeked);
      if (gen !== this.seekPreviewGen) {
        v.currentTime = restore;
        if (!wasPaused) void v.play();
        return;
      }
      try {
        const canvas = document.createElement('canvas');
        const w = 176;
        const vw = v.videoWidth;
        const vh = v.videoHeight;
        const h = vw > 0 ? Math.round((vh / vw) * w) || 99 : 99;
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext('2d');
        if (ctx && vw > 0) ctx.drawImage(v, 0, 0, w, h);
        const src = canvas.toDataURL('image/jpeg', 0.72);
        this.seekPreview.update((s) =>
          gen === this.seekPreviewGen ? { ...s, src } : s,
        );
      } finally {
        v.currentTime = restore;
        if (!wasPaused) void v.play().catch(() => {});
      }
    };
    v.addEventListener('seeked', onSeeked);
  }

  skipPlaybackSec(delta: number): void {
    const v = this.videoEl();
    if (!v) return;
    const dur = Number.isFinite(v.duration) ? v.duration : this.playbackDurationSec();
    const maxT = dur > 0 ? dur : v.currentTime + delta;
    const next = Math.max(0, Math.min(maxT, v.currentTime + delta));
    v.currentTime = next;
    this.playbackCurrentSec.set(next);
  }

  formatPlaybackTime(sec: number): string {
    if (!Number.isFinite(sec) || sec < 0) return '0:00';
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return `${m}:${s.toString().padStart(2, '0')}`;
  }

  formatBytes(bytes?: number | null): string {
    if (bytes == null) return '—';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  }
}
