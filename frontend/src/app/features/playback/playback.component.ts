import { Component, DestroyRef, inject, OnInit, signal, computed, ViewChild } from '@angular/core';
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
import { ToastrService } from 'ngx-toastr';
import { TranslateModule } from '@ngx-translate/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { debounceTime, distinctUntilChanged } from 'rxjs/operators';

import { CameraService, RecordingChunk } from '../../core/services/camera.service';
import { TokenService } from '../../core/services/token.service';
import { CameraResponse } from '../../core/models';
import { environment } from '../../../environments/environment';
import { MediaStreamKind } from '../../core/models/media-stream-kind';
import { MediaPlayerComponent } from '../../shared/components/media-player/media-player.component';

@Component({
  selector: 'app-playback',
  standalone: true,
  imports: [
    CommonModule, ReactiveFormsModule, MatCardModule, MatIconModule, MatButtonModule,
    MatSelectModule, MatDatepickerModule, MatNativeDateModule, MatListModule, MatInputModule,
    MatProgressSpinnerModule, TranslateModule, MediaPlayerComponent,
  ],
  providers: [DatePipe],
  templateUrl: './playback.component.html',
  styles: [`
    .chunk-item { cursor: pointer; transition: all 0.2s; }
    .chunk-item:hover { background: rgba(59, 130, 246, 0.1); }
    .chunk-item.active { background: rgba(59, 130, 246, 0.2); border-left: 3px solid var(--accent-blue); }
  `]
})
export class PlaybackComponent implements OnInit {
  @ViewChild('videoSurface') videoSurface?: MediaPlayerComponent;

  readonly playbackStreamKinds = [MediaStreamKind.Html5Recording];

  private fb = inject(FormBuilder);
  private destroyRef = inject(DestroyRef);
  private cameraService = inject(CameraService);
  private tokenService = inject(TokenService);
  private toastr = inject(ToastrService);
  private datePipe = inject(DatePipe);

  cameras = signal<CameraResponse[]>([]);
  chunks = signal<RecordingChunk[]>([]);
  loading = signal(false);
  videoError = signal(false);
  videoLoading = signal(false);
  /** Current playback position (seconds) for timeline UI */
  playbackCurrentSec = signal(0);
  playbackDurationSec = signal(0);
  /** กำลังลากแถบ seek — ไม่อัปเดตจาก timeupdate เพื่อไม่ให้แถบกระตุก */
  seekDragging = signal(false);

  selectedChunk = signal<RecordingChunk | null>(null);

  /** ชื่อกล้องที่เลือกอยู่ (แสดงใน overlay แทน UUID) */
  selectedCameraName = computed(() => {
    const cameraId = this.filterForm.value.cameraId;
    if (!cameraId) return 'Camera';
    return this.cameras().find((c) => c.id === cameraId)?.name ?? 'Camera';
  });

  filterForm = this.fb.group({
    cameraId: [''],
    date: [new Date()]
  });

  get currentVideoUrl(): string | null {
    const chunk = this.selectedChunk();
    if (!chunk) return null;
    return `${environment.apiUrl.replace('/api/v1', '')}${chunk.path}`;
  }

  ngOnInit(): void {
    const companyId = this.tokenService.getCompanyId() ?? undefined;
    this.cameraService.list(companyId).subscribe({
      next: (cams) => {
        this.cameras.set(cams);
        if (cams.length > 0) {
          this.filterForm.patchValue({ cameraId: cams[0].id });
          this.loadRecordings();
        }
      },
      error: () => this.toastr.error('Failed to load cameras')
    });

    // debounce form changes — หลีกเลี่ยง API call ซ้ำ + cleanup อัตโนมัติเมื่อ destroy
    this.filterForm.valueChanges.pipe(
      debounceTime(300),
      distinctUntilChanged((a, b) => a.cameraId === b.cameraId && a.date?.toDateString() === b.date?.toDateString()),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(() => {
      this.loadRecordings();
    });
  }

  loadRecordings(): void {
    const vals = this.filterForm.value;
    if (!vals.cameraId || !vals.date) {
      this.chunks.set([]);
      return;
    }

    const companyId = this.tokenService.getCompanyId() ?? undefined;
    const dateStr = this.datePipe.transform(vals.date, 'yyyy-MM-dd')!;

    this.loading.set(true);
    this.chunks.set([]);
    this.selectedChunk.set(null);
    this.videoError.set(false);

    this.cameraService.getRecordings(vals.cameraId, dateStr, companyId).subscribe({
      next: (data) => {
        this.chunks.set(data);
        if (data.length > 0) {
          this.selectedChunk.set(data[0]);
        }
        this.loading.set(false);
      },
      error: () => {
        this.toastr.error('Failed to load recordings');
        this.loading.set(false);
      }
    });
  }

  selectChunk(chunk: RecordingChunk): void {
    this.selectedChunk.set(chunk);
    this.videoError.set(false);
    this.videoLoading.set(true);
    this.seekDragging.set(false);
    this.playbackCurrentSec.set(0);
    this.playbackDurationSec.set(0);
  }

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

  formatBytes(bytes?: number): string {
    if (!bytes) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  }
}
