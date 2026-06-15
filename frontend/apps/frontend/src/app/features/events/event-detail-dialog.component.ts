import { DatePipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { MAT_DIALOG_DATA, MatDialogModule } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';
import { EventResponse } from '../../core/models';
import { EventDetailViewComponent } from './event-detail-view.component';

/** เปิดจาก `MatDialog` — ส่ง `EventResponse` เป็น `data` */
@Component({
  selector: 'app-event-detail-dialog',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [MatDialogModule, MatButtonModule, MatIconModule, TranslateModule, DatePipe, EventDetailViewComponent],
  template: `
    <div mat-dialog-title class="flex flex-wrap items-start gap-3 gap-y-2 !pb-3 !m-0">
      <div class="flex min-w-0 flex-1 flex-col gap-1">
        <span class="text-lg font-semibold tracking-tight" style="color: var(--text-primary);">
          {{ 'EVENTS.DETAIL_TITLE' | translate }}
        </span>
        <span class="text-xs font-mono break-all" style="color: var(--text-muted);">{{ data.id }}</span>
      </div>
      <div class="flex flex-shrink-0 flex-wrap items-center gap-2">
        <span
          class="inline-flex items-center rounded-lg px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wider"
          style="background: rgba(245, 158, 11, 0.12); color: var(--accent-orange); border: 1px solid rgba(245, 158, 11, 0.25);"
        >
          {{ data.event_type }}
        </span>
        <span
          class="inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-medium"
          style="background: var(--bg-input); color: var(--text-secondary); border: 1px solid var(--border-color);"
        >
          <mat-icon class="!text-[14px] !w-[14px] !h-[14px]" style="color: var(--accent-cyan);">schedule</mat-icon>
          {{ data.created_at | date: 'medium' }}
        </span>
      </div>
    </div>
    <mat-dialog-content class="!mt-0 !max-h-[min(88vh,920px)] !overflow-y-auto">
      <app-event-detail-view [event]="data" />
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button mat-dialog-close type="button" class="!rounded-xl !px-5">
        {{ 'EVENTS.DETAIL_CLOSE' | translate }}
      </button>
    </mat-dialog-actions>
  `,
})
export class EventDetailDialogComponent {
  data: EventResponse = inject(MAT_DIALOG_DATA);
}
