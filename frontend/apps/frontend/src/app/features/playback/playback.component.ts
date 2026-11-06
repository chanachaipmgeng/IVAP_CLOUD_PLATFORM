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
import { MatInputModule } from '@angular/material/input';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { PageEvent } from '@angular/material/paginator';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { debounceTime, distinctUntilChanged } from 'rxjs/operators';

import { CameraService, RecordingChunk } from '@app/core/services/camera.service';
import { EventService } from '@app/core/services/event.service';
import { TokenService } from '@app/core/services/token.service';
import { CameraResponse } from '@app/core/models';
import { MediaStreamKind } from '@app/core/models/media-stream-kind';
import { MediaPlayerComponent } from '@app/shared/components/media-player/media-player.component';
import { resolveApiMediaUrl } from '@app/core/utils/api-media-url';
import { PlaybackShortcutsDialogComponent } from './playback-shortcuts-dialog.component';
import { AIStudioService } from '@app/core/services/ai-studio.service';
import { DatasetResponse } from '@app/core/models';
import {
  DateRangeFilterComponent,
  DateRangeFilterChange,
} from '@app/shared/components/date-range-filter/date-range-filter.component';
import { PLAYBACK_DATE_RANGE_PROFILE } from '@app/core/config/date-range-filter.config';
import { IvapPaginatorComponent } from '@app/shared/components/ivap-paginator/ivap-paginator.component';
import { IVAP_PLAYBACK_PAGE_SIZE_OPTIONS } from '@app/shared/components/ivap-paginator/ivap-paginator.constants';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { MatFormFieldModule } from '@angular/material/form-field';
import {
  IVAP_FIELD_WIDTH_FILTER_LG_ROW,
  IVAP_FIELD_WIDTH_FILTER_MD_ROW,
  IVAP_FIELD_WIDTH_FILTER_SEARCH_LG_FLEX,
} from '@app/shared/components/ivap-form-field/ivap-form-field.constants';
import {
  DateRangePreset,
  addDays,
  coercePresetForBoundedApi,
  endOfDayExclusive,
  inclusiveEndDate,
  resolveActiveBounds,
  resolvePresetBounds,
  startOfDay,
} from '@app/core/utils/date-range';

/** Max calendar span for one list request (matches API limit strategy). */
const PLAYBACK_MAX_RANGE_DAYS = 31;
const PLAYBACK_FETCH_LIMIT = 500;

type SourceFilter = 'all' | 'event' | 'filesystem';

function dayKeyFromChunk(chunk: RecordingChunk): string {
  const raw = chunk.created_at ?? chunk.start_time;
  if (!raw) return 'unknown';
  const t = new Date(raw);
  if (!Number.isFinite(t.getTime())) return String(raw).slice(0, 10);
  const y = t.getFullYear();
  const m = String(t.getMonth() + 1).padStart(2, '0');
  const day = String(t.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

@Component({
  selector: 'app-playback',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    CommonModule,
    ReactiveFormsModule,
    MatCardModule,
    MatIconModule,
    MatButtonModule,
    MatSelectModule,
    MatInputModule,
    DateRangeFilterComponent,
    MatProgressSpinnerModule,
    MatProgressBarModule,
    MatTooltipModule,
    RouterLink,
    TranslateModule,
    MediaPlayerComponent,
    IvapPaginatorComponent,
    MatFormFieldModule,
    IvapFormFieldDirective,
  ],
  providers: [DatePipe],
  templateUrl: './playback.component.html',
  styles: [
    `
      .clip-card {
        cursor: pointer;
        transition:
          background 0.2s,
          border-color 0.2s,
          transform 0.15s;
        border: 1px solid transparent;
      }
      .clip-card:hover {
        background: rgba(6, 182, 212, 0.08);
        border-color: rgba(6, 182, 212, 0.25);
      }
      .clip-card.active {
        background: rgba(6, 182, 212, 0.14);
        border-color: rgba(6, 182, 212, 0.45);
        box-shadow: inset 3px 0 0 var(--accent-cyan);
      }
      .day-group-header {
        position: sticky;
        top: 0;
        z-index: 2;
        backdrop-filter: blur(8px);
      }
      .preset-toggle ::ng-deep .mat-button-toggle-label-content {
        line-height: 28px;
        padding: 0 10px;
        font-size: 12px;
      }
    `,
  ],
})
export class PlaybackComponent implements OnInit {
  @ViewChild('videoSurface') videoSurface?: MediaPlayerComponent;

  readonly playbackStreamKinds = [MediaStreamKind.Html5Recording];
  readonly defaultListPageSize = 20;
  readonly listPageSizeOptions = [...IVAP_PLAYBACK_PAGE_SIZE_OPTIONS];
  readonly fieldWidthLgRow = IVAP_FIELD_WIDTH_FILTER_LG_ROW;
  readonly fieldWidthMdRow = IVAP_FIELD_WIDTH_FILTER_MD_ROW;
  readonly fieldWidthSearchLgFlex = IVAP_FIELD_WIDTH_FILTER_SEARCH_LG_FLEX;
  readonly maxRangeDays = PLAYBACK_MAX_RANGE_DAYS;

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
  /** Raw items from API (newest first, up to PLAYBACK_FETCH_LIMIT). */
  chunks = signal<RecordingChunk[]>([]);
  recordingsTotal = signal(0);
  listPageIndex = signal(0);
  listPageSize = signal(this.defaultListPageSize);
  loading = signal(false);
  recordingsLoadError = signal(false);
  videoError = signal(false);
  videoLoading = signal(false);
  playbackCurrentSec = signal(0);
  playbackDurationSec = signal(0);
  seekDragging = signal(false);
  heatmapGradient = signal('transparent');

  seekPreview = signal<{
    visible: boolean;
    left: number;
    top: number;
    src: string | null;
  }>({ visible: false, left: 0, top: 0, src: null });

  private seekPreviewGen = 0;
  private seekPreviewTimer: ReturnType<typeof setTimeout> | null = null;

  autoPlayNext = signal(true);
  playbackSpeed = signal(1);
  readonly speedOptions = [0.25, 0.5, 0.75, 1, 1.25, 1.5, 2];

  selectedChunk = signal<RecordingChunk | null>(null);

  filterForm = this.fb.group({
    cameraId: [''],
    dateRange: ['30' as DateRangePreset],
    startDate: [null as Date | null],
    endDate: [null as Date | null],
    sourceFilter: ['all' as SourceFilter],
    searchQuery: [''],
  });

  readonly playbackDateProfile = PLAYBACK_DATE_RANGE_PROFILE;

  datePreset = signal<DateRangePreset>('30');
  dateStart = signal<Date | null>(null);
  dateEnd = signal<Date | null>(null);
  readonly playbackHintParams = { max: PLAYBACK_MAX_RANGE_DAYS };

  selectedCameraName = computed(() => {
    const cameraId = this.filterForm.value.cameraId;
    if (!cameraId) return 'Camera';
    return this.cameras().find((c) => c.id === cameraId)?.name ?? 'Camera';
  });

  resolvedVideoUrl = computed(() => {
    const chunk = this.selectedChunk();
    if (!chunk?.path) return null;
    return resolveApiMediaUrl(chunk.path);
  });

  rangeBounds = computed(() => this.resolveRangeBounds());

  rangeSummaryLabel = computed(() => {
    const b = this.rangeBounds();
    if (!b) return '';
    const s = this.datePipe.transform(b.start, 'd MMM y');
    const e = this.datePipe.transform(inclusiveEndDate(b), 'd MMM y');
    return s === e ? (s ?? '') : `${s} – ${e}`;
  });

  filteredChunks = computed(() => {
    let items = [...this.chunks()];
    const src = this.filterForm.value.sourceFilter;
    if (src && src !== 'all') {
      items = items.filter((c) => c.source === src);
    }
    const q = (this.filterForm.value.searchQuery ?? '').trim().toLowerCase();
    if (q) {
      items = items.filter((c) => {
        const parts = [
          c.filename,
          c.event_type,
          c.start_time,
          c.created_at,
          c.source,
        ]
          .filter(Boolean)
          .join(' ')
          .toLowerCase();
        return parts.includes(q);
      });
    }
    return items;
  });

  listTruncated = computed(
    () => this.recordingsTotal() > this.chunks().length && this.chunks().length >= PLAYBACK_FETCH_LIMIT,
  );

  filteredTotal = computed(() => this.filteredChunks().length);

  pagedChunks = computed(() => {
    const list = this.filteredChunks();
    const skip = this.listPageIndex() * this.listPageSize();
    return list.slice(skip, skip + this.listPageSize());
  });

  /** Day groups for the current results page (sticky headers). */
  groupedPagedChunks = computed(() => {
    const groups: { dayKey: string; items: RecordingChunk[] }[] = [];
    const map = new Map<string, RecordingChunk[]>();
    for (const c of this.pagedChunks()) {
      const key = dayKeyFromChunk(c);
      map.set(key, [...(map.get(key) ?? []), c]);
    }
    for (const [dayKey, items] of map) {
      groups.push({ dayKey, items });
    }
    groups.sort((a, b) => b.dayKey.localeCompare(a.dayKey));
    return groups;
  });

  currentChunkIndex = computed(() => {
    const cur = this.selectedChunk();
    if (!cur) return -1;
    return this.filteredChunks().findIndex((c) => c.path === cur.path);
  });

  hasNextChunk = computed(() => {
    const idx = this.currentChunkIndex();
    return idx >= 0 && idx < this.filteredChunks().length - 1;
  });

  hasPrevChunk = computed(() => this.currentChunkIndex() > 0);

  eventsQueryParams = computed(() => {
    const b = this.rangeBounds();
    const cam = this.filterForm.value.cameraId;
    if (!b || !cam) return null;
    return {
      camera_id: cam,
      start_date: b.start.toISOString(),
      end_date: b.end.toISOString(),
    };
  });

  private readonly route = inject(ActivatedRoute);

  ngOnInit(): void {
    const today = new Date();
    this.filterForm.patchValue(
      {
        endDate: today,
        startDate: addDays(today, -29),
      },
      { emitEvent: false },
    );

    const initial = resolvePresetBounds('30');
    if (initial) {
      this.dateStart.set(initial.start);
      this.dateEnd.set(inclusiveEndDate(initial));
    }

    const companyId = this.tokenService.getCompanyId() ?? undefined;
    this.cameraService.list(companyId).subscribe({
      next: (cams) => {
        this.cameras.set(cams);
        if (cams.length > 0) {
          this.applyDeepLinkFilters(cams);
          this.loadRecordings();
        }
      },
      error: () => this.toastr.error(this.translate.instant('TOAST.CAMERA_LOAD_FAIL')),
    });

    const resetListPage = () => this.listPageIndex.set(0);

    this.filterForm
      .get('searchQuery')!
      .valueChanges.pipe(debounceTime(200), takeUntilDestroyed(this.destroyRef))
      .subscribe(() => resetListPage());

    this.filterForm
      .get('sourceFilter')!
      .valueChanges.pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => resetListPage());

    this.filterForm.valueChanges
      .pipe(
        debounceTime(300),
        distinctUntilChanged(
          (a, b) =>
            a.cameraId === b.cameraId &&
            a.dateRange === b.dateRange &&
            a.startDate?.toDateString() === b.startDate?.toDateString() &&
            a.endDate?.toDateString() === b.endDate?.toDateString(),
        ),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe(() => {
        resetListPage();
        this.loadRecordings();
      });
  }

  onDateRangeChange(change: DateRangeFilterChange): void {
    const preset = coercePresetForBoundedApi(change.preset, '30');
    this.datePreset.set(preset);
    this.dateStart.set(change.startDate);
    this.dateEnd.set(change.endDate);
    this.filterForm.patchValue({
      dateRange: preset,
      startDate: change.startDate,
      endDate: change.endDate,
    });
  }

  /** Prefill from Command Center incident: `?camera_id=&start_date=`. */
  private applyDeepLinkFilters(cams: CameraResponse[]): void {
    const qp = this.route.snapshot.queryParamMap;
    const cameraId = qp.get('camera_id');
    const startRaw = qp.get('start_date');

    let selectedId = cams[0].id;
    if (cameraId && cams.some((c) => c.id === cameraId)) {
      selectedId = cameraId;
    }

    const patch: {
      cameraId: string;
      dateRange?: DateRangePreset;
      startDate?: Date;
      endDate?: Date;
    } = { cameraId: selectedId };

    if (startRaw) {
      const anchor = new Date(startRaw);
      if (!Number.isNaN(anchor.getTime())) {
        const dayStart = new Date(anchor);
        dayStart.setHours(0, 0, 0, 0);
        const end = new Date();
        end.setHours(23, 59, 59, 999);
        this.datePreset.set('custom');
        this.dateStart.set(dayStart);
        this.dateEnd.set(end);
        patch.dateRange = 'custom';
        patch.startDate = dayStart;
        patch.endDate = end;
      }
    }

    this.filterForm.patchValue(patch, { emitEvent: false });
  }

  resolveRangeBounds(): { start: Date; end: Date } | null {
    const preset = (this.filterForm.value.dateRange ?? '30') as DateRangePreset;
    return resolveActiveBounds(
      preset,
      this.filterForm.value.startDate ?? null,
      this.filterForm.value.endDate ?? null,
    );
  }

  dayGroupLabel(dayKey: string): string {
    if (dayKey === 'unknown') return dayKey;
    const d = new Date(dayKey + 'T12:00:00');
    if (!Number.isFinite(d.getTime())) return dayKey;
    return this.datePipe.transform(d, 'fullDate') ?? dayKey;
  }

  @HostListener('document:keydown', ['$event'])
  onKeyDown(event: KeyboardEvent): void {
    const target = event.target as HTMLElement;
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
        this.toastr.info('-10s', '', {
          timeOut: 800,
          positionClass: 'toast-bottom-center',
          toastClass: 'toast-mini',
        });
        break;
      case 'ArrowRight':
        event.preventDefault();
        this.skipPlaybackSec(10);
        this.toastr.info('+10s', '', {
          timeOut: 800,
          positionClass: 'toast-bottom-center',
          toastClass: 'toast-mini',
        });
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
      ...APP_M3_DIALOG_DEFAULTS,
      width: 'min(380px, 92vw)',
      maxWidth: '92vw',
      autoFocus: 'first-heading',
    });
  }

  togglePlayPause(): void {
    const v = this.videoEl();
    if (!v) return;
    if (v.paused) v.play();
    else v.pause();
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
        v.requestFullscreen?.().catch(() => undefined);
      });
    } else {
      document.exitFullscreen();
    }
  }

  playNextChunk(): void {
    const idx = this.currentChunkIndex();
    const list = this.filteredChunks();
    if (idx >= 0 && idx < list.length - 1) {
      this.selectChunk(list[idx + 1]);
    }
  }

  playPrevChunk(): void {
    const idx = this.currentChunkIndex();
    const list = this.filteredChunks();
    if (idx > 0) {
      this.selectChunk(list[idx - 1]);
    }
  }

  onVideoEnded(): void {
    if (this.autoPlayNext() && this.hasNextChunk()) {
      this.playNextChunk();
    }
  }

  toggleAutoPlayNext(): void {
    this.autoPlayNext.update((v) => !v);
  }

  loadRecordings(): void {
    const vals = this.filterForm.value;
    if (!vals.cameraId) {
      this.chunks.set([]);
      this.recordingsTotal.set(0);
      return;
    }

    const bounds = this.resolveRangeBounds();
    if (!bounds) return;

    const spanDays =
      (bounds.end.getTime() - bounds.start.getTime()) / (24 * 60 * 60 * 1000);
    if (spanDays > PLAYBACK_MAX_RANGE_DAYS) {
      this.toastr.warning(this.translate.instant('PLAYBACK.RANGE_TOO_LONG', { max: PLAYBACK_MAX_RANGE_DAYS }));
      return;
    }

    const companyId = this.tokenService.getCompanyId() ?? undefined;
    const dateStr = this.datePipe.transform(bounds.start, 'yyyy-MM-dd')!;

    this.loading.set(true);
    this.recordingsLoadError.set(false);
    const preservePath = this.selectedChunk()?.path;
    this.chunks.set([]);
    this.selectedChunk.set(null);
    this.videoError.set(false);

    this.cameraService
      .getRecordings(vals.cameraId, dateStr, companyId, {
        startDateISO: bounds.start.toISOString(),
        endDateISO: bounds.end.toISOString(),
        skip: 0,
        limit: PLAYBACK_FETCH_LIMIT,
      })
      .subscribe({
        next: (res) => {
          this.chunks.set(res.items);
          this.recordingsTotal.set(res.total);
          this.loading.set(false);
          const visible = this.filteredChunks();
          if (!visible.length) {
            this.selectedChunk.set(null);
            return;
          }
          const match = preservePath ? visible.find((i) => i.path === preservePath) : undefined;
          this.selectedChunk.set(match ?? visible[0]);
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

  onListPage(ev: PageEvent): void {
    if (ev.pageSize !== this.listPageSize()) {
      this.listPageSize.set(ev.pageSize);
      this.listPageIndex.set(0);
    } else {
      this.listPageIndex.set(ev.pageIndex);
    }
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
      this.studio.listDatasets().subscribe({
        next: (rows: DatasetResponse[]) => {
          if (rows.length === 0) {
            this.toastr.warning(this.translate.instant('PLAYBACK.SAVE_FRAME_NO_DATASET'));
            return;
          }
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

  private _loadSeekHeatmap(): void {
    const chunk = this.selectedChunk();
    const camId = this.filterForm.value.cameraId;
    const dur = this.playbackDurationSec();
    if (!chunk || !camId || !Number.isFinite(dur) || dur < 1) {
      this.heatmapGradient.set('transparent');
      return;
    }
    const clipStartMs = new Date(chunk.created_at || chunk.start_time).getTime();
    if (!Number.isFinite(clipStartMs)) {
      this.heatmapGradient.set('transparent');
      return;
    }
    const clipEndMs = clipStartMs + dur * 1000;
    const clipDay = new Date(clipStartMs);
    const start = startOfDay(clipDay);
    const end = endOfDayExclusive(clipDay);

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
        this.seekPreview.update((s) => (gen === this.seekPreviewGen ? { ...s, src } : s));
      } finally {
        v.currentTime = restore;
        if (!wasPaused) void v.play().catch(() => undefined);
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

  clipTimeLabel(chunk: RecordingChunk): string {
    if (chunk.created_at) {
      return this.datePipe.transform(chunk.created_at, 'medium') ?? chunk.created_at;
    }
    return chunk.start_time ?? '—';
  }
}
