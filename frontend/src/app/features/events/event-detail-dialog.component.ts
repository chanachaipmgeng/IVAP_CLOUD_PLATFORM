import { Component, inject } from '@angular/core';
import { MAT_DIALOG_DATA, MatDialogModule } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { TranslateModule } from '@ngx-translate/core';
import { EventResponse } from '../../core/models';
import { EventDetailViewComponent } from './event-detail-view.component';

/** เปิดจาก `MatDialog` — ส่ง `EventResponse` เป็น `data` */
@Component({
  selector: 'app-event-detail-dialog',
  standalone: true,
  imports: [MatDialogModule, MatButtonModule, TranslateModule, EventDetailViewComponent],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">{{ 'EVENTS.DETAIL_TITLE' | translate }}</h2>
    <mat-dialog-content class="!max-h-[min(85vh,900px)]">
      <app-event-detail-view [event]="data" />
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button mat-dialog-close style="color: var(--text-muted);">
        {{ 'EVENTS.DETAIL_CLOSE' | translate }}
      </button>
    </mat-dialog-actions>
  `,
})
export class EventDetailDialogComponent {
  data: EventResponse = inject(MAT_DIALOG_DATA);
}
