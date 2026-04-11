import { Component, inject, OnInit, signal } from '@angular/core';
import { DatePipe, SlicePipe } from '@angular/common';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { MatMenuModule } from '@angular/material/menu';
import { MatDialog } from '@angular/material/dialog';
import { EventService } from '../../core/services/event.service';
import { ExportService } from '../../core/services/export.service';
import { EventResponse } from '../../core/models';
import { EventSnapshotDialogComponent } from './event-snapshot-dialog.component';

@Component({
  selector: 'app-event-list',
  standalone: true,
  imports: [
    MatTableModule, MatButtonModule, MatIconModule,
    MatPaginatorModule, MatMenuModule, DatePipe, SlicePipe,
  ],
  templateUrl: './event-list.component.html',
})
export class EventListComponent implements OnInit {
  private eventService = inject(EventService);
  private exportService = inject(ExportService);
  private dialog = inject(MatDialog);

  events = signal<EventResponse[]>([]);
  total = signal(0);
  pageSize = 20;
  displayedColumns = ['event_type', 'confidence', 'pipeline_id', 'created_at', 'actions'];

  ngOnInit(): void { this.loadEvents(0); }

  loadEvents(skip: number): void {
    this.eventService.list({ skip, limit: this.pageSize }).subscribe({
      next: (data) => { this.events.set(data.items); this.total.set(data.total); },
    });
  }

  onPage(event: PageEvent): void {
    this.loadEvents(event.pageIndex * event.pageSize);
  }

  viewDetail(event: EventResponse): void {
    this.dialog.open(EventSnapshotDialogComponent, { width: '600px', data: event });
  }

  exportExcel(): void {
    const data = this.events().map((e) => ({
      Type: e.event_type, Confidence: e.confidence != null ? `${(e.confidence * 100).toFixed(0)}%` : '--',
      Pipeline: e.pipeline_id, Time: e.created_at,
    }));
    this.exportService.exportToExcel(data, 'events', 'Events');
  }

  exportPDF(): void {
    const columns = ['Type', 'Confidence', 'Pipeline', 'Time'];
    const rows = this.events().map((e) => [
      e.event_type, e.confidence != null ? `${(e.confidence * 100).toFixed(0)}%` : '--',
      e.pipeline_id.slice(0, 8) + '...', new Date(e.created_at).toLocaleString(),
    ]);
    this.exportService.exportToPDF(columns, rows, 'events', 'Event Report');
  }
}
