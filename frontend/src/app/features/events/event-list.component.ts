import { Component, computed, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { debounceTime, distinctUntilChanged } from 'rxjs/operators';
import { DatePipe, UpperCasePipe } from '@angular/common';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { MatMenuModule } from '@angular/material/menu';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { MatInputModule } from '@angular/material/input';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { MatSnackBar } from '@angular/material/snack-bar';
import { ToastrService } from 'ngx-toastr';
import { EventService } from '../../core/services/event.service';
import { ExportService } from '../../core/services/export.service';
import { PipelineService } from '../../core/services/pipeline.service';
import { BulkDeleteEventsRequest, EventResponse, PipelineResponse } from '../../core/models';
import { resolveApiMediaUrl } from '../../core/utils/api-media-url';
import {
  eventListPrimaryLabel,
  eventListSecondaryHint,
} from '../../core/utils/event-display';
import { faceMatchesSummary } from '../../core/utils/face-matches-summary';
import { APP_DIALOG_DEFAULTS } from '../../core/dialog/app-dialog-defaults';
import { EventDetailDialogComponent } from './event-detail-dialog.component';
import {
  EventDeleteRangeDialogComponent,
  EventDeleteRangeDialogData,
} from './event-delete-range-dialog.component';
import {
  ConfirmDialogComponent,
  ConfirmDialogData,
} from '../../shared/components/confirm-dialog/confirm-dialog.component';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { WebSocketService } from '../../core/services/websocket.service';
import { TokenService } from '../../core/services/token.service';
import {
  DataTableToolbarComponent,
  DataTableColumn,
} from '../../shared/components/data-table-toolbar/data-table-toolbar.component';
import { SkeletonLoaderComponent } from '../../shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state.component';
import { UiPrefsService } from '../../core/services/ui-prefs.service';

/** Readable pipeline label for filters (camera + model, not raw UUID). */
function pipelineSelectLabel(p: PipelineResponse): string {
  const cam = (p.camera_name ?? '').trim() || 'Camera';
  const mod =
    (p.model_name ?? '').trim() || (p.model_type ?? '').trim() || 'Model';
  return `${cam} → ${mod}`;
}

@Component({
  selector: 'app-event-list',
  standalone: true,
  imports: [
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatPaginatorModule,
    MatMenuModule,
    MatButtonToggleModule,
    MatFormFieldModule,
    MatSelectModule,
    MatInputModule,
    MatCheckboxModule,
    MatSlideToggleModule,
    MatTooltipModule,
    ReactiveFormsModule,
    DatePipe,
    UpperCasePipe,
    TranslateModule,
    MatProgressBarModule,
    DataTableToolbarComponent,
    SkeletonLoaderComponent,
    EmptyStateComponent,
  ],
  templateUrl: './event-list.component.html',
})
export class EventListComponent implements OnInit {
  private eventService = inject(EventService);
  private exportService = inject(ExportService);
  private pipelineService = inject(PipelineService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private snack = inject(MatSnackBar);
  private destroyRef = inject(DestroyRef);
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private wsService = inject(WebSocketService);
  private tokenService = inject(TokenService);
  private translate = inject(TranslateService);
  protected uiPrefs = inject(UiPrefsService);

  /** มี query จาก Playback — ใช้แสดงแถบแจ้ง + ปุ่มล้าง */
  playbackQueryActive = signal(false);

  /** Table column metadata for `app-data-table-toolbar`. `select`/`actions` are required. */
  readonly tableId = 'events';
  readonly tableColumns: DataTableColumn[] = [
    { id: 'select', labelKey: 'BULK.SELECT_ALL', required: true },
    { id: 'snapshot', labelKey: 'EVENTS.COL_SNAPSHOT' },
    { id: 'summary', labelKey: 'EVENTS.COL_SUMMARY' },
    { id: 'confidence', labelKey: 'EVENTS.COL_CONFIDENCE' },
    { id: 'status', labelKey: 'EVENTS.COL_STATUS' },
    { id: 'pipeline', labelKey: 'EVENTS.COL_PIPELINE' },
    { id: 'created_at', labelKey: 'EVENTS.COL_TIME' },
    { id: 'actions', labelKey: 'EVENTS.COL_ACTIONS', required: true },
  ];
  /** Column visibility selection from the toolbar (overrides default ordering). */
  visibleColumns = signal<string[]>([]);

  /** Keyword search (server: event_type + payload text). */
  searchControl = new FormControl('', { nonNullable: true });

  events = signal<EventResponse[]>([]);
  total = signal(0);
  currentSkip = 0;
  pageSize = 20;
  loading = signal(false);

  viewMode = signal<'all' | 'faces'>('all');
  filterPipelineId = signal<string>('');
  filterStatus = signal<string>('');
  pipelines = signal<{ id: string; label: string }[]>([]);
  /** pipeline_id → "Camera → Model" for table rows */
  pipelineLabelById = computed(() => {
    const m = new Map<string, string>();
    for (const p of this.pipelines()) {
      m.set(p.id, p.label);
    }
    return m;
  });
  pageIndex = signal(0);

  /** New detection events while this page is open (WS), matching current filters */
  pendingNewCount = signal(0);
  /** When on, prepend synthetic rows from WS (still increment pendingNewCount for awareness) */
  livePrepend = signal(false);

  // ─── Bulk Selection ───────────────────────────────────────────────────────
  /** IDs ที่ผู้ใช้เลือก (checkbox) */
  selectedIds = signal<Set<string>>(new Set());
  bulkLoading = signal(false);

  /** true ถ้า select all ในหน้าปัจจุบัน */
  isAllSelected = computed(() => {
    const ids = this.selectedIds();
    const rows = this.events();
    return rows.length > 0 && rows.every((e) => ids.has(e.id.toString()));
  });

  /** true ถ้าเลือกบางส่วน (สำหรับ indeterminate state) */
  isIndeterminate = computed(() => {
    const ids = this.selectedIds();
    const rows = this.events();
    const selected = rows.filter((e) => ids.has(e.id.toString())).length;
    return selected > 0 && selected < rows.length;
  });

  selectedCount = computed(() => this.selectedIds().size);

  displayedColumns = computed(() => {
    const base = [
      'select',
      'snapshot',
      'summary',
      'confidence',
      'status',
      'pipeline',
      'created_at',
      'actions',
    ];
    const visible = this.visibleColumns();
    if (!visible.length) return base;
    return base.filter((id) => visible.includes(id) || id === 'select' || id === 'actions');
  });

  ngOnInit(): void {
    this.route.queryParamMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((qm) => {
      this.playbackQueryActive.set(
        !!(qm.get('camera_id')?.trim() || qm.get('start_date')?.trim()),
      );
      this.currentSkip = 0;
      this.pageIndex.set(0);
      this.loadEvents(0);
    });
    this.pipelineService.list().subscribe({
      next: (rows) =>
        this.pipelines.set(rows.map((p) => ({ id: p.id, label: pipelineSelectLabel(p) }))),
      error: () => this.pipelines.set([]),
    });
    this.searchControl.valueChanges
      .pipe(debounceTime(400), distinctUntilChanged(), takeUntilDestroyed(this.destroyRef))
      .subscribe(() => {
        this.currentSkip = 0;
        this.pageIndex.set(0);
        this.loadEvents(0);
      });

    this.wsService
      .connectEvents()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (ev) => this._onWsEvent(ev),
      });
  }

  refreshNewFromServer(): void {
    this.pendingNewCount.set(0);
    this.loadEvents(this.currentSkip);
  }

  toggleLivePrepend(checked: boolean): void {
    this.livePrepend.set(!!checked);
  }

  private _onWsEvent(ev: Record<string, unknown>): void {
    if (!this._wsMatchesFilters(ev)) return;
    this.pendingNewCount.update((n) => n + 1);
    if (this.livePrepend()) {
      const row = this._eventFromWs(ev);
      if (row) {
        this.events.update((list) => {
          const next = [row, ...list];
          return next.slice(0, this.pageSize);
        });
        this.total.update((t) => t + 1);
      }
    }
  }

  private _wsMatchesFilters(ev: Record<string, unknown>): boolean {
    const myCo = this.tokenService.getCompanyId();
    const co = ev['company_id'] != null ? String(ev['company_id']).trim() : '';
    if (myCo && co && co !== myCo) return false;

    const eventType = String(ev['event_type'] ?? '');
    if (!eventType || eventType.startsWith('PIPELINE_')) return false;

    if (this.viewMode() === 'faces' && eventType !== 'face_recognition') return false;

    const fp = this.filterPipelineId().trim();
    const pid = String(ev['pipeline_id'] ?? '').trim();
    if (fp && pid !== fp) return false;

    const st = this.filterStatus().trim();
    if (st) {
      const rowSt = String(ev['status'] ?? 'pending').trim();
      if (rowSt !== st) return false;
    }

    const qm = this.route.snapshot.queryParamMap;
    const camQ = qm.get('camera_id')?.trim();
    const camEv = ev['camera_id'] != null ? String(ev['camera_id']).trim() : '';
    if (camQ && camEv && camEv !== camQ) return false;

    const q = this.searchControl.value.trim().toLowerCase();
    if (q) {
      const et = eventType.toLowerCase();
      const payload = ev['payload'];
      let blob = et;
      try {
        if (payload != null && typeof payload === 'object') {
          blob += JSON.stringify(payload).toLowerCase();
        }
      } catch {
        /* ignore */
      }
      if (!blob.includes(q)) return false;
    }

    return true;
  }

  private _eventFromWs(ev: Record<string, unknown>): EventResponse | null {
    const myCo = this.tokenService.getCompanyId() ?? '';
    const pid = String(ev['pipeline_id'] ?? '').trim();
    if (!pid) return null;
    const ts =
      typeof ev['timestamp'] === 'string'
        ? (ev['timestamp'] as string)
        : new Date().toISOString();
    const id = `ws-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
    const confRaw = ev['confidence'];
    const confidence =
      typeof confRaw === 'number' ? confRaw : typeof confRaw === 'string' ? Number(confRaw) : null;
    const cam = ev['camera_id'] != null ? String(ev['camera_id']).trim() : '';
    const pl = ev['payload'];
    const payload =
      pl != null && typeof pl === 'object' ? (pl as Record<string, unknown>) : null;
    return {
      id,
      pipeline_id: pid,
      camera_id: cam || null,
      company_id: String(ev['company_id'] ?? myCo),
      event_type: String(ev['event_type'] ?? 'event'),
      payload,
      snapshot_url: (ev['snapshot_url'] as string | null) ?? null,
      clip_url: (ev['clip_url'] as string | null) ?? null,
      confidence: Number.isFinite(confidence as number) ? (confidence as number) : null,
      status: String(ev['status'] ?? 'pending'),
      handled_by: null,
      handled_at: null,
      created_at: ts,
    };
  }

  clearPlaybackQueryParams(): void {
    void this.router.navigate(['/app/events'], { queryParams: {} });
  }

  setViewMode(mode: 'all' | 'faces'): void {
    if (mode === this.viewMode()) return;
    this.viewMode.set(mode);
    this.currentSkip = 0;
    this.pageIndex.set(0);
    this.selectedIds.set(new Set());
    this.loadEvents(0);
  }

  onFilterChange(): void {
    this.currentSkip = 0;
    this.pageIndex.set(0);
    this.selectedIds.set(new Set());
    this.loadEvents(0);
  }

  faceSummary(row: EventResponse): string {
    return faceMatchesSummary(row.payload);
  }

  snapshotUrl(url: string | null | undefined): string | null {
    return resolveApiMediaUrl(url);
  }

  primaryLabel(row: EventResponse): string {
    return eventListPrimaryLabel(row);
  }

  secondaryHint(row: EventResponse): string | null {
    return eventListSecondaryHint(row);
  }

  pipelineLabel(pipelineId: string): string {
    return this.pipelineLabelById().get(pipelineId) ?? `${pipelineId.slice(0, 8)}…`;
  }

  loadEvents(skip: number): void {
    this.currentSkip = skip;
    this.pageIndex.set(this.pageSize ? Math.floor(skip / this.pageSize) : 0);
    const limit = this.pageSize;
    const pipelineId = this.filterPipelineId() || undefined;
    const status = this.filterStatus() || undefined;
    const q = this.searchControl.value.trim() || undefined;
    const qm = this.route.snapshot.queryParamMap;
    const cameraId = qm.get('camera_id')?.trim() || undefined;
    const startDate = qm.get('start_date')?.trim() || undefined;
    const endDate = qm.get('end_date')?.trim() || undefined;

    const req =
      this.viewMode() === 'faces'
        ? this.eventService.listFaces({
            skip,
            limit,
            pipeline_id: pipelineId,
            camera_id: cameraId,
            status,
            q,
            start_date: startDate,
            end_date: endDate,
          })
        : this.eventService.list({
            skip,
            limit,
            pipeline_id: pipelineId,
            camera_id: cameraId,
            status,
            q,
            start_date: startDate,
            end_date: endDate,
          });

    this.loading.set(true);
    req.subscribe({
      next: (data) => {
        this.events.set(data.items);
        this.total.set(data.total);
        this.pendingNewCount.set(0);
        // ล้าง selection เมื่อโหลดข้อมูลใหม่
        this.selectedIds.set(new Set());
        this.loading.set(false);
      },
      error: (err: any) => {
        this.loading.set(false);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  // ─── Bulk Selection Methods ───────────────────────────────────────────────

  toggleSelectAll(): void {
    const rows = this.events();
    if (this.isAllSelected()) {
      this.selectedIds.set(new Set());
    } else {
      this.selectedIds.set(new Set(rows.map((e) => e.id.toString())));
    }
  }

  toggleSelectRow(id: string): void {
    this.selectedIds.update((set) => {
      const next = new Set(set);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  }

  isRowSelected(id: string): boolean {
    return this.selectedIds().has(id);
  }

  clearSelection(): void {
    this.selectedIds.set(new Set());
  }

  // ─── Bulk Actions ─────────────────────────────────────────────────────────

  private currentDeleteFilters(): Omit<BulkDeleteEventsRequest, 'event_ids' | 'delete_media'> {
    const qm = this.route.snapshot.queryParamMap;
    const body: BulkDeleteEventsRequest = {
      pipeline_id: this.filterPipelineId() || undefined,
      camera_id: qm.get('camera_id')?.trim() || undefined,
      status: this.filterStatus() || undefined,
      q: this.searchControl.value.trim() || undefined,
      start_date: qm.get('start_date')?.trim() || undefined,
      end_date: qm.get('end_date')?.trim() || undefined,
    };
    if (this.viewMode() === 'faces') {
      body.event_type = 'face_recognition';
    }
    return body;
  }

  private filterSummaryForDelete(): string {
    const parts: string[] = [];
    if (this.viewMode() === 'faces') parts.push('face_recognition');
    const fp = this.filterPipelineId();
    if (fp) parts.push(`pipeline=${fp.slice(0, 8)}…`);
    const st = this.filterStatus();
    if (st) parts.push(`status=${st}`);
    const q = this.searchControl.value.trim();
    if (q) parts.push(`q=${q}`);
    const qm = this.route.snapshot.queryParamMap;
    const cam = qm.get('camera_id')?.trim();
    if (cam) parts.push(`camera=${cam.slice(0, 8)}…`);
    return parts.length ? parts.join(', ') : this.translate.instant('EVENTS.DELETE_RANGE_NO_EXTRA_FILTERS');
  }

  bulkDeleteSelected(): void {
    const ids = [...this.selectedIds()];
    if (!ids.length) return;
    const data: ConfirmDialogData = {
      title: this.translate.instant('EVENTS.DELETE_SELECTED_TITLE'),
      message: this.translate.instant('EVENTS.DELETE_SELECTED_MSG', { count: ids.length }),
      confirmText: this.translate.instant('EVENTS.DELETE_CONFIRM_BTN'),
      cancelText: this.translate.instant('CONFIRM_DIALOG.BTN_CANCEL'),
      color: 'warn',
      icon: 'delete_forever',
    };
    this.dialog
      .open(ConfirmDialogComponent, { ...APP_DIALOG_DEFAULTS, data })
      .afterClosed()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((ok) => {
        if (!ok) return;
        this.bulkLoading.set(true);
        this.eventService
          .bulkDelete({ event_ids: ids, delete_media: true })
          .subscribe({
            next: (res) => {
              this.bulkLoading.set(false);
              this.selectedIds.set(new Set());
              this.toastr.success(
                this.translate.instant('EVENTS.DELETE_OK', {
                  deleted: res.deleted,
                  media: res.media_files_removed,
                }),
              );
              this.loadEvents(this.currentSkip);
            },
            error: (err) => {
              this.bulkLoading.set(false);
              this.toastr.error(
                err.error?.detail || this.translate.instant('TOAST.ERROR'),
                this.translate.instant('TOAST.ERROR'),
              );
            },
          });
      });
  }

  openDeleteByRangeDialog(): void {
    const dialogData: EventDeleteRangeDialogData = {
      filterSummary: this.filterSummaryForDelete(),
    };
    this.dialog
      .open(EventDeleteRangeDialogComponent, { ...APP_DIALOG_DEFAULTS, data: dialogData })
      .afterClosed()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((result: { start_date: string; end_date: string; delete_media: boolean } | undefined) => {
        if (!result) return;
        const data: ConfirmDialogData = {
          title: this.translate.instant('EVENTS.DELETE_RANGE_CONFIRM_TITLE'),
          message: this.translate.instant('EVENTS.DELETE_RANGE_CONFIRM_MSG'),
          confirmText: this.translate.instant('EVENTS.DELETE_CONFIRM_BTN'),
          cancelText: this.translate.instant('CONFIRM_DIALOG.BTN_CANCEL'),
          color: 'warn',
          icon: 'warning',
        };
        this.dialog
          .open(ConfirmDialogComponent, { ...APP_DIALOG_DEFAULTS, data })
          .afterClosed()
          .pipe(takeUntilDestroyed(this.destroyRef))
          .subscribe((ok) => {
            if (!ok) return;
            this.bulkLoading.set(true);
            this.eventService
              .bulkDelete({
                ...this.currentDeleteFilters(),
                start_date: result.start_date,
                end_date: result.end_date,
                delete_media: result.delete_media,
              })
              .subscribe({
                next: (res) => {
                  this.bulkLoading.set(false);
                  this.toastr.success(
                    this.translate.instant('EVENTS.DELETE_OK', {
                      deleted: res.deleted,
                      media: res.media_files_removed,
                    }),
                  );
                  this.loadEvents(0);
                },
                error: (err) => {
                  this.bulkLoading.set(false);
                  this.toastr.error(
                    err.error?.detail || this.translate.instant('TOAST.ERROR'),
                    this.translate.instant('TOAST.ERROR'),
                  );
                },
              });
          });
      });
  }

  bulkHandleSelected(status: 'handled' | 'dismissed'): void {
    const ids = [...this.selectedIds()];
    if (!ids.length) return;

    // Snapshot previous status for undo + optimistic UI flip.
    const previous = new Map<string, string>();
    this.events.update((list) =>
      list.map((e) => {
        if (ids.includes(e.id)) {
          previous.set(e.id, e.status);
          return { ...e, status };
        }
        return e;
      }),
    );
    this.selectedIds.set(new Set());

    this.bulkLoading.set(true);
    this.eventService.bulkHandle(ids, status).subscribe({
      next: (res) => {
        this.bulkLoading.set(false);
        const snack = this.snack.open(
          this.translate.instant('TOAST.BULK_UPDATE_OK', { count: res.updated, status: res.status }),
          this.translate.instant('BULK.UNDO'),
          { duration: 5000, panelClass: 'cyber-snackbar' },
        );
        snack.onAction().subscribe(() => this.undoBulk(previous));
      },
      error: (err) => {
        this.bulkLoading.set(false);
        // Rollback optimistic changes on server failure.
        this.undoBulk(previous, /* silent */ true);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.BULK_UPDATE_FAIL'), this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  /**
   * Re-apply previous statuses in the local signal. Bulk handle only acts on `pending`
   * events on the server side and the backend currently doesn't expose a way to "un-handle"
   * to `pending`, so undo is intentionally UI-only — the next refresh will hydrate from the
   * authoritative server state.
   */
  private undoBulk(previous: Map<string, string>, _silent = false): void {
    if (!previous.size) return;
    this.events.update((list) =>
      list.map((e) => {
        const prev = previous.get(e.id);
        return prev != null ? { ...e, status: prev } : e;
      }),
    );
  }

  // ─── Single-row Actions ───────────────────────────────────────────────────

  handleEvent(id: string, status: 'handled' | 'dismissed'): void {
    this.eventService.handle(id, { status }).subscribe({
      next: () => {
        this.toastr.success(this.translate.instant('TOAST.EVENT_STATUS_SUCCESS', { status }), this.translate.instant('TOAST.SUCCESS'));
        this.loadEvents(this.currentSkip);
      },
      error: (err) => this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR')),
    });
  }

  onPage(event: PageEvent): void {
    this.pageSize = event.pageSize;
    this.loadEvents(event.pageIndex * event.pageSize);
  }

  viewDetail(event: EventResponse): void {
    this.dialog.open(EventDetailDialogComponent, {
      ...APP_DIALOG_DEFAULTS,
      data: event,
    });
  }

  // ─── Export ───────────────────────────────────────────────────────────────

  exportExcel(): void {
    const isFace = this.viewMode() === 'faces';
    const data: Record<string, unknown>[] = this.events().map((e) => ({
      Label: eventListPrimaryLabel(e),
      Pipeline: this.pipelineLabel(e.pipeline_id),
      Type: eventListSecondaryHint(e) ?? e.event_type,
      Confidence: e.confidence != null ? `${(e.confidence * 100).toFixed(0)}%` : '--',
      Time: e.created_at,
      ...(isFace ? { 'Face matches': faceMatchesSummary(e.payload) } : {}),
    }));
    this.exportService.exportToExcel(data, 'events', isFace ? 'Face events' : 'Events');
  }

  exportPDF(): void {
    const isFace = this.viewMode() === 'faces';
    const columns = ['Label', 'Pipeline', 'Confidence', 'Time'];
    const rows = this.events().map((e) => [
      eventListPrimaryLabel(e),
      this.pipelineLabel(e.pipeline_id),
      e.confidence != null ? `${(e.confidence * 100).toFixed(0)}%` : '--',
      new Date(e.created_at).toLocaleString(),
    ]);
    this.exportService.exportToPDF(
      columns,
      rows,
      'events',
      isFace ? 'Face event report' : 'Event Report',
    );
  }
}
