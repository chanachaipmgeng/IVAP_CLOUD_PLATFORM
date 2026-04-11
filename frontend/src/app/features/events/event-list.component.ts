import { Component, inject, OnInit } from '@angular/core';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { DatePipe, SlicePipe } from '@angular/common';
import { EventService } from '../../core/services/event.service';
import { EventResponse } from '../../core/models';

@Component({
  selector: 'app-event-list',
  standalone: true,
  imports: [MatTableModule, MatButtonModule, MatIconModule, MatPaginatorModule, DatePipe, SlicePipe],
  templateUrl: './event-list.component.html',
})
export class EventListComponent implements OnInit {
  private eventService = inject(EventService);
  events: EventResponse[] = [];
  total = 0;
  pageSize = 20;
  displayedColumns = ['event_type', 'confidence', 'pipeline_id', 'created_at'];

  ngOnInit(): void {
    this.loadEvents(0);
  }

  loadEvents(skip: number): void {
    this.eventService.list({ skip, limit: this.pageSize }).subscribe({
      next: (data) => {
        this.events = data.items;
        this.total = data.total;
      },
    });
  }

  onPage(event: PageEvent): void {
    this.loadEvents(event.pageIndex * event.pageSize);
  }
}
