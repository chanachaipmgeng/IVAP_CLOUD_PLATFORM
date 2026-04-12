import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { DatePipe, SlicePipe } from '@angular/common';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { MatMenuModule } from '@angular/material/menu';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { MatDialog } from '@angular/material/dialog';
import { ToastrService } from 'ngx-toastr';
import { EventService } from '../../core/services/event.service';
import { ExportService } from '../../core/services/export.service';
import { PipelineService } from '../../core/services/pipeline.service';
import { EventResponse } from '../../core/models';
import { EventSnapshotDialogComponent } from './event-snapshot-dialog.component';

export function faceMatchesSummary(payload: Record<string, unknown> | null | undefined): string {
  const raw = payload?.['detections'];
  if (!Array.isArray(raw) || raw.length === 0) return '—';
  const faces = raw.filter((d) => String((d as Record<string, unknown>)['label'] ?? '').startsWith('face'));
  if (!faces.length) return '—';
  const names = faces.map((d) => {
    const m = (d as Record<string, unknown>)['matched_user'];
    return m != null && String(m).trim() !== '' ? String(m) : 'Unknown';
  });
  return [...new Set(names)].join(', ');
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
    DatePipe,
    SlicePipe,
  ],
  templateUrl: './event-list.component.html',
})
export class EventListComponent implements OnInit {
  private eventService = inject(EventService);
  private exportService = inject(ExportService);
  private pipelineService = inject(PipelineService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);

  events = signal<EventResponse[]>([]);
  total = signal(0);
  currentSkip = 0;
  pageSize = 20;

  viewMode = signal<'all' | 'faces'>('all');
  filterPipelineId = signal<string>('');
  filterStatus = signal<string>('');
  pipelines = signal<{ id: string; label: string }[]>([]);
  pageIndex = signal(0);

  displayedColumns = computed(() =>
    this.viewMode() === 'faces'
      ? ['face_matches', 'confidence', 'status', 'pipeline_id', 'created_at', 'actions']
      : ['event_type', 'confidence', 'status', 'pipeline_id', 'created_at', 'actions'],
  );

  ngOnInit(): void {
    this.pipelineService.list().subscribe({
      next: (rows) =>
        this.pipelines.set(
          rows.map((p) => ({ id: p.id, label: `Pipeline ${p.id.slice(0, 8)}…` })),
        ),
      error: () => this.pipelines.set([]),
    });
    this.loadEvents(0);
  }

  setViewMode(mode: 'all' | 'faces'): void {
    if (mode === this.viewMode()) return;
    this.viewMode.set(mode);
    this.currentSkip = 0;
    this.pageIndex.set(0);
    this.loadEvents(0);
  }

  onFilterChange(): void {
    this.currentSkip = 0;
    this.pageIndex.set(0);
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

    const req =
      this.viewMode() === 'faces'
        ? this.eventService.listFaces({ skip, limit, pipeline_id: pipelineId, status })
        : this.eventService.list({ skip, limit, pipeline_id: pipelineId, status });

    req.subscribe({
      next: (data) => {
        this.events.set(data.items);
        this.total.set(data.total);
      },
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to load events', 'Error'),
    });
  }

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
    this.dialog.open(EventSnapshotDialogComponent, { width: '600px', data: event });
  }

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
