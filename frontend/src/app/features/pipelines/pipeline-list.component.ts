import { Component, computed, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { SlicePipe } from '@angular/common';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { MatTableModule } from '@angular/material/table';
import { MatSortModule, Sort } from '@angular/material/sort';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { forkJoin, interval, of, Subject } from 'rxjs';
import { catchError, debounceTime, distinctUntilChanged, filter } from 'rxjs/operators';
import { APP_DIALOG_DEFAULTS } from '../../core/dialog/app-dialog-defaults';
import { PipelineService } from '../../core/services/pipeline.service';
import { WebSocketService } from '../../core/services/websocket.service';
import { PipelineHealthResponse, PipelineResponse } from '../../core/models';
import { TokenService } from '../../core/services/token.service';
import { PipelineDialogComponent, PipelineDialogData } from './pipeline-dialog.component';
import { ConfirmDialogComponent, ConfirmDialogData } from '../../shared/components/confirm-dialog/confirm-dialog.component';
import { AppBadgeComponent } from '../../shared/components/app-badge/app-badge.component';
import { SkeletonLoaderComponent } from '../../shared/components/skeleton-loader/skeleton-loader.component';

@Component({
  selector: 'app-pipeline-list',
  standalone: true,
  imports: [
    SlicePipe,
    RouterLink,
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatChipsModule,
    MatTooltipModule,
    MatPaginatorModule,
    MatSortModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonToggleModule,
    TranslateModule,
    MatProgressBarModule,
    AppBadgeComponent,
    SkeletonLoaderComponent,
  ],
  templateUrl: './pipeline-list.component.html',
})
export class PipelineListComponent implements OnInit {
  private pipelineService = inject(PipelineService);
  private wsService = inject(WebSocketService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private destroyRef = inject(DestroyRef);
  private tokenService = inject(TokenService);
  private translate = inject(TranslateService);

  pipelines = signal<PipelineResponse[]>([]);
  /** healthy flag from GET /pipelines/{id}/health (running pipelines only) */
  healthById = signal<Record<string, boolean>>({});
  displayedColumns = ['pipeline', 'stream', 'location', 'status', 'actions'];

  totalPipelines = signal(0);
  pageIndex = signal(0);
  pageSize = signal(20);
  loading = signal(false);

  /** true เมื่อ WebSocket events กำลัง active — ใช้แสดง real-time indicator ใน UI */
  wsConnected = signal(false);

  /** Filter / search state */
  searchQuery = signal('');
  statusFilter = signal<'all' | 'running' | 'stopped' | 'error'>('all');
  private searchSubject = new Subject<string>();
  /** เมื่อ WS แจ้ง pipeline ที่ไม่อยู่ในหน้า paginate ปัจจุบัน — โหลดรายการใหม่แบบ debounce */
  private missedPipelineStatus$ = new Subject<void>();
  sortActive = signal('');   // column key
  sortDirection = signal<'asc' | 'desc' | ''>('');

  runningCount = computed(() => this.pipelines().filter((p) => p.status === 'running').length);
  stoppedCount = computed(() => this.pipelines().filter((p) => p.status === 'stopped').length);
  errorCount = computed(() => this.pipelines().filter((p) => p.status === 'error').length);

  /** Main title: camera → model, or short id if names missing. */
  primaryLabel(row: PipelineResponse): string {
    if (row.camera_name && row.model_name) {
      return `${row.camera_name} → ${row.model_name}`;
    }
    if (row.camera_name) return row.camera_name;
    if (row.model_name) return row.model_name;
    return row.id;
  }

  truncateUrl(url: string | null | undefined, max = 44): string {
    if (!url) return '—';
    const t = url.trim();
    if (t.length <= max) return t;
    return `${t.slice(0, max)}\u2026`;
  }

  ngOnInit(): void {
    this.loadPipelines();
    this._subscribeRealtimeStatus();
    this.missedPipelineStatus$
      .pipe(debounceTime(400), takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.loadPipelines());
    this.wsService.wsReconnected$
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => {
        this.wsConnected.set(true);
        this.loadPipelines();
      });
    interval(45_000)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.refreshHealthForRunning(this.pipelines()));

    // Debounced search
    this.searchSubject.pipe(
      debounceTime(300),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(q => {
      this.searchQuery.set(q);
      this.pageIndex.set(0);
      this.loadPipelines();
    });

    this._subscribePipelineStatus();
  }

  onSearchInput(event: Event): void {
    this.searchSubject.next((event.target as HTMLInputElement).value);
  }

  onStatusFilterChange(value: string): void {
    this.statusFilter.set(value as 'all' | 'running' | 'stopped' | 'error');
    this.pageIndex.set(0);
    this.loadPipelines();
  }

  onSortChange(sort: Sort): void {
    this.sortActive.set(sort.active);
    this.sortDirection.set(sort.direction);
    this.pageIndex.set(0);
    this.loadPipelines();
  }

  /**
   * อ่านสถานะแถวจากข้อความ WS — รองรับทั้งฟิลด์ ``status`` และ ``event_type`` จาก worker
   */
  private _derivePipelineStatusFromWsEvent(event: Record<string, unknown>): string | null {
    const raw = event['status'];
    if (typeof raw === 'string' && raw.trim()) {
      return raw.trim();
    }
    const et = event['event_type'];
    if (et === 'PIPELINE_STARTED') return 'running';
    if (et === 'PIPELINE_STOPPED') return 'stopped';
    if (et === 'PIPELINE_ERROR') return 'error';
    return null;
  }

  /**
   * Subscribe WebSocket `/events` — ข้อความควบคุม pipeline ต้องมี ``company_id`` ให้ตรง tenant (ฝั่ง API/worker)
   */
  private _subscribeRealtimeStatus(): void {
    this.wsService
      .connectEvents()
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        filter(
          (e) =>
            typeof e['event_type'] === 'string' &&
            (e['event_type'] as string).startsWith('PIPELINE_'),
        ),
      )
      .subscribe({
        next: (event) => {
          this.wsConnected.set(true);
          const pipelineId = event['pipeline_id'] as string | undefined;
          const newStatus = this._derivePipelineStatusFromWsEvent(event);
          if (!pipelineId || !newStatus) return;

          this.pipelines.update((list) => {
            const ix = list.findIndex((p) => p.id === pipelineId);
            if (ix < 0) {
              this.missedPipelineStatus$.next();
              return list;
            }
            return list.map((p) =>
              p.id === pipelineId ? { ...p, status: newStatus } : p,
            );
          });
          this.refreshHealthForRunning(this.pipelines());
        },
        error: () => {
          this.wsConnected.set(false);
          this.loadPipelines();
        },
      });
  }

  private _subscribePipelineStatus(): void {
    this.wsService.connectPipelineStatus().pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe({
      next: (event) => {
        const pipelineId = event['pipeline_id'] as string;
        const eventType = event['event_type'] as string;
        if (!pipelineId) return;

        if (eventType === 'PIPELINE_HEALTH') {
          const isHealthy = Boolean(event['worker_heartbeat']);
          this.healthById.update(h => ({ ...h, [pipelineId]: isHealthy }));
        } else if (eventType === 'PIPELINE_STOPPED') {
          // Worker is stopped or degraded to the point of being dead, update UI
          this.pipelines.update((list) => {
            return list.map(p => p.id === pipelineId ? { ...p, status: 'stopped' } : p);
          });
          this.healthById.update(h => {
            const newH = { ...h };
            delete newH[pipelineId];
            return newH;
          });
        }
      }
    });
  }

  loadPipelines(): void {
    const q = this.searchQuery().trim() || undefined;
    const status = this.statusFilter() === 'all' ? undefined : this.statusFilter();
    const sortBy = this.sortActive() && this.sortDirection() ? this.sortActive() : undefined;
    const sortDir = this.sortDirection() || undefined;
    this.loading.set(true);
    this.pipelineService.listPaged({
      skip: this.pageIndex() * this.pageSize(),
      limit: this.pageSize(),
      q,
      status,
      sort_by: sortBy,
      sort_dir: sortDir,
    }).subscribe({
      next: (data) => {
        this.pipelines.set(data.items);
        this.totalPipelines.set(data.total);
        this._openFromQueryParamsIfNeeded(data.items);
        this.refreshHealthForRunning(data.items);
        this.loading.set(false);
      },
      error: (err) => {
        this.loading.set(false);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.PIPELINE_LOAD_FAIL'), this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  workerHealthy(row: PipelineResponse): boolean | undefined {
    if (row.status !== 'running') return undefined;
    const m = this.healthById();
    return m[row.id];
  }

  onPageChange(ev: PageEvent): void {
    this.pageIndex.set(ev.pageIndex);
    this.pageSize.set(ev.pageSize);
    this.loadPipelines();
  }

  private refreshHealthForRunning(rows: PipelineResponse[]): void {
    const running = rows.filter((p) => p.status === 'running');
    if (!running.length) {
      this.healthById.set({});
      return;
    }
    const companyId = this.tokenService.getCompanyId() ?? undefined;
    this.pipelineService.getHealthBatch(
      running.map((p) => p.id),
      companyId,
    ).subscribe((list) => {
      const m: Record<string, boolean> = {};
      for (const h of list) {
        m[String(h.pipeline_id)] = h.healthy;
      }
      this.healthById.set(m);
    });
  }

  /** Deep-link from Cameras: ``/app/pipelines?camera_id=&openRoi=1`` or ``?newPipelineCamera=``. */
  private _openFromQueryParamsIfNeeded(data: PipelineResponse[]): void {
    const q = this.route.snapshot.queryParamMap;
    const camId = q.get('camera_id')?.trim();
    const openRoi = q.get('openRoi') === '1' || q.get('openRoi') === 'true';
    const newCam = q.get('newPipelineCamera')?.trim();
    // Phase 2.5 — "Apply to pipeline" deep-link from Algorithm Store
    const prefillAlgorithm = q.get('prefill_algorithm')?.trim();
    if (!camId && !newCam && !prefillAlgorithm) return;

    const clearQs = () =>
      this.router.navigate([], {
        relativeTo: this.route,
        queryParams: {},
        replaceUrl: true,
      });

    if (prefillAlgorithm && !camId && !newCam) {
      clearQs();
      this.openDialog(undefined, { prefillAlgorithmCode: prefillAlgorithm });
      return;
    }

    if (camId) {
      const pl = data.find((p) => p.camera_id === camId);
      if (pl) {
        clearQs();
        this.openDialog(pl, { focusRoi: openRoi });
      } else {
        clearQs();
        this.toastr.warning(
          '\u0e22\u0e31\u0e07\u0e44\u0e21\u0e48\u0e21\u0e35 pipeline \u0e2a\u0e33\u0e2b\u0e23\u0e31\u0e1a\u0e01\u0e25\u0e49\u0e2d\u0e07\u0e19\u0e35\u0e49 \u2014 \u0e2a\u0e23\u0e49\u0e32\u0e07 pipeline \u0e41\u0e25\u0e49\u0e27\u0e08\u0e36\u0e07\u0e15\u0e31\u0e49\u0e07\u0e04\u0e48\u0e32 ROI \u0e44\u0e14\u0e49',
          'ROI / Pipeline',
        );
        this.openDialog(undefined, { defaultCameraId: camId });
      }
      return;
    }

    if (newCam) {
      clearQs();
      this.openDialog(undefined, { defaultCameraId: newCam });
    }
  }

  /** Row click opens live only for running pipelines (actions column stops propagation). */
  onPipelineRowClick(row: PipelineResponse): void {
    if (row.status !== 'running') return;
    void this.router.navigate(['/app', 'live', row.id], { queryParamsHandling: 'merge' });
  }

  openDialog(
    pipeline?: PipelineResponse,
    opts?: { focusRoi?: boolean; defaultCameraId?: string | null; prefillAlgorithmCode?: string | null },
  ): void {
    let data: PipelineDialogData = pipeline ?? null;
    if (pipeline && opts?.focusRoi) {
      data = { pipeline, focusRoi: true };
    } else if (!pipeline && (opts?.defaultCameraId || opts?.prefillAlgorithmCode)) {
      data = {
        pipeline: null,
        defaultCameraId: opts.defaultCameraId ?? null,
        prefillAlgorithmCode: opts.prefillAlgorithmCode ?? null,
      };
    }
    this.dialog
      .open(PipelineDialogComponent, { ...APP_DIALOG_DEFAULTS, data })
      .afterClosed()
      .subscribe((result) => {
        if (result) this.loadPipelines();
      });
  }

  startPipeline(id: string): void {
    const previous = this.pipelines().find((p) => p.id === id)?.status ?? 'stopped';
    // Optimistic flip first so the UI feels instant; rollback on failure.
    this.pipelines.update((list) =>
      list.map((p) => (p.id === id ? { ...p, status: 'running' } : p)),
    );
    this.pipelineService.start(id).subscribe({
      next: () => {
        this.toastr.success(this.translate.instant('TOAST.PIPELINE_STARTED'), this.translate.instant('TOAST.SUCCESS'));
        this.refreshHealthForRunning(this.pipelines());
      },
      error: (err) => {
        this.pipelines.update((list) =>
          list.map((p) => (p.id === id ? { ...p, status: previous } : p)),
        );
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.PIPELINE_START_FAIL'), this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  stopPipeline(id: string): void {
    const previous = this.pipelines().find((p) => p.id === id)?.status ?? 'running';
    this.pipelines.update((list) =>
      list.map((p) => (p.id === id ? { ...p, status: 'stopped' } : p)),
    );
    this.pipelineService.stop(id).subscribe({
      next: () => {
        this.toastr.success(this.translate.instant('TOAST.PIPELINE_STOPPED'), this.translate.instant('TOAST.SUCCESS'));
      },
      error: (err) => {
        this.pipelines.update((list) =>
          list.map((p) => (p.id === id ? { ...p, status: previous } : p)),
        );
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.PIPELINE_STOP_FAIL'), this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  deletePipeline(pipeline: PipelineResponse): void {
    const isRunning = pipeline.status === 'running';
    const data: ConfirmDialogData = {
      title: this.translate.instant('CONFIRM_DIALOG.DELETE_PIPELINE_TITLE'),
      message: isRunning
        ? this.translate.instant('CONFIRM_DIALOG.DELETE_PIPELINE_RUNNING')
        : this.translate.instant('CONFIRM_DIALOG.DELETE_PIPELINE_STOPPED'),
      confirmText: this.translate.instant('CONFIRM_DIALOG.BTN_DELETE'),
      cancelText: this.translate.instant('CONFIRM_DIALOG.BTN_CANCEL'),
      color: 'warn',
      icon: 'delete_forever',
    };
    this.dialog
      .open(ConfirmDialogComponent, { ...APP_DIALOG_DEFAULTS, data })
      .afterClosed()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((confirmed) => {
        if (!confirmed) return;
        this.pipelineService.delete(pipeline.id).subscribe({
          next: () => {
            this.toastr.success(this.translate.instant('TOAST.PIPELINE_DELETED'), this.translate.instant('TOAST.SUCCESS'));
            this.loadPipelines();
          },
          error: (err) => this.toastr.error(err.error?.detail || this.translate.instant('TOAST.PIPELINE_DELETE_FAIL'), this.translate.instant('TOAST.ERROR')),
        });
      });
  }
}
