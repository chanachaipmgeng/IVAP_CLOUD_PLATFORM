import { Component, computed, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { debounceTime, distinctUntilChanged } from 'rxjs/operators';
import { DatePipe, SlicePipe } from '@angular/common';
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
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { ToastrService } from 'ngx-toastr';
import { EventService } from '../../core/services/event.service';
import { ExportService } from '../../core/services/export.service';
import { PipelineService } from '../../core/services/pipeline.service';
import { EventResponse, PipelineResponse } from '../../core/models';
import { faceMatchesSummary } from '../../core/utils/face-matches-summary';
import { EventDetailDialogComponent } from './event-detail-dialog.component';
import { TranslateModule } from '@ngx-translate/core';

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
    MatTooltipModule,
    ReactiveFormsModule,
    DatePipe,
    SlicePipe,
    TranslateModule,
  ],
  templateUrl: './event-list.component.html',
})
export class EventListComponent implements OnInit {
  private eventService = inject(EventService);
  private exportService = inject(ExportService);
  private pipelineService = inject(PipelineService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private destroyRef = inject(DestroyRef);
  private route = inject(ActivatedRoute);
  private router = inject(Router);

  /** มี query จาก Playback — ใช้แสดงแถบแจ้ง + ปุ่มล้าง */
  playbackQueryActive = signal(false);

  /** Keyword search (server: event_type + payload text). */
  searchControl = new FormControl('', { nonNullable: true });

  events = signal<EventResponse[]>([]);
  total = signal(0);
  currentSkip = 0;
  pageSize = 20;

  viewMode = signal<'all' | 'faces'>('all');
  filterPipelineId = signal<string>('');
  filterStatus = signal<string>('');
  pipelines = signal<{ id: string; label: string }[]>([]);
  pageIndex = signal(0);

  // ─── Bulk Selection ───────────────────────────────────────────────────────
  /** IDs ที่ผู้ใช้เลือก (checkbox) */
  selectedIds = signal<Set<string>>(new Set());
  bulkLoading = signal(false);

  /** true ถ้า select all ในหน้าปัจจุบัน */
  isAllSelected = computed(() => {
    const ids = this.selectedIds();
    const pending = this.events().filter((e) => e.status === 'pending');
    return pending.length > 0 && pending.every((e) => ids.has(e.id.toString()));
  });

  /** true ถ้าเลือกบางส่วน (สำหรับ indeterminate state) */
  isIndeterminate = computed(() => {
    const ids = this.selectedIds();
    const pending = this.events().filter((e) => e.status === 'pending');
    const selected = pending.filter((e) => ids.has(e.id.toString())).length;
    return selected > 0 && selected < pending.length;
  });

  selectedCount = computed(() => this.selectedIds().size);

  displayedColumns = computed(() =>
    this.viewMode() === 'faces'
      ? ['select', 'face_matches', 'confidence', 'status', 'pipeline_id', 'created_at', 'actions']
      : ['select', 'event_type', 'confidence', 'status', 'pipeline_id', 'created_at', 'actions'],
  );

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

    req.subscribe({
      next: (data) => {
        this.events.set(data.items);
        this.total.set(data.total);
        // ล้าง selection เมื่อโหลดข้อมูลใหม่
        this.selectedIds.set(new Set());
      },
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to load events', 'Error'),
    });
  }

  // ─── Bulk Selection Methods ───────────────────────────────────────────────

  toggleSelectAll(): void {
    const pending = this.events().filter((e) => e.status === 'pending');
    if (this.isAllSelected()) {
      this.selectedIds.set(new Set());
    } else {
      this.selectedIds.set(new Set(pending.map((e) => e.id.toString())));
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

  bulkHandleSelected(status: 'handled' | 'dismissed'): void {
    const ids = [...this.selectedIds()];
    if (!ids.length) return;

    this.bulkLoading.set(true);
    this.eventService.bulkHandle(ids, status).subscribe({
      next: (res) => {
        this.bulkLoading.set(false);
        this.toastr.success(
          `อัปเดต ${res.updated} events เป็น "${res.status}" สำเร็จ`,
          'Bulk Update',
        );
        this.selectedIds.set(new Set());
        this.loadEvents(this.currentSkip);
      },
      error: (err) => {
        this.bulkLoading.set(false);
        this.toastr.error(err.error?.detail || 'Bulk update failed', 'Error');
      },
    });
  }

  // ─── Single-row Actions ───────────────────────────────────────────────────

  handleEvent(id: string, status: 'handled' | 'dismissed'): void {
    this.eventService.handle(id, { status }).subscribe({
      next: () => {
        this.toastr.success(`Event ${status}`, 'Success');
        this.loadEvents(this.currentSkip);
      },
      error: (err) => this.toastr.error(err.error?.detail || `Failed to ${status} event`, 'Error'),
    });
  }

  onPage(event: PageEvent): void {
    this.pageSize = event.pageSize;
    this.loadEvents(event.pageIndex * event.pageSize);
  }

  viewDetail(event: EventResponse): void {
    this.dialog.open(EventDetailDialogComponent, {
      width: 'min(720px, 96vw)',
      maxHeight: '90vh',
      data: event,
      autoFocus: false,
    });
  }

  // ─── Export ───────────────────────────────────────────────────────────────

  exportExcel(): void {
    const isFace = this.viewMode() === 'faces';
    const data: Record<string, unknown>[] = this.events().map((e) => {
      const base: Record<string, unknown> = {
        Type: e.event_type,
        Confidence: e.confidence != null ? `${(e.confidence * 100).toFixed(0)}%` : '--',
        Pipeline: e.pipeline_id,
        Time: e.created_at,
      };
      if (isFace) base['Face matches'] = faceMatchesSummary(e.payload);
      return base;
    });
    this.exportService.exportToExcel(data, 'events', isFace ? 'Face events' : 'Events');
  }

  exportPDF(): void {
    const isFace = this.viewMode() === 'faces';
    const columns = isFace
      ? ['Face matches', 'Confidence', 'Pipeline', 'Time']
      : ['Type', 'Confidence', 'Pipeline', 'Time'];
    const rows = this.events().map((e) =>
      isFace
        ? [
            faceMatchesSummary(e.payload),
            e.confidence != null ? `${(e.confidence * 100).toFixed(0)}%` : '--',
            e.pipeline_id.slice(0, 8) + '...',
            new Date(e.created_at).toLocaleString(),
          ]
        : [
            e.event_type,
            e.confidence != null ? `${(e.confidence * 100).toFixed(0)}%` : '--',
            e.pipeline_id.slice(0, 8) + '...',
            new Date(e.created_at).toLocaleString(),
          ],
    );
    this.exportService.exportToPDF(columns, rows, 'events', isFace ? 'Face event report' : 'Event Report');
  }
}
