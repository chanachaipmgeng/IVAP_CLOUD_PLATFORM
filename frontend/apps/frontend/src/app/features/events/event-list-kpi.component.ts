import { Component, input } from '@angular/core';
import { TranslateModule } from '@ngx-translate/core';
import { KpiGridComponent } from '@app/shared/components/kpi-grid/kpi-grid.component';
import { StatisticsCardComponent } from '@app/shared/components/statistics-card/statistics-card.component';

/** Presentational KPI strip for the events list (Total / Pending / Handled / Media). */
@Component({
  selector: 'app-event-list-kpi',
  standalone: true,
  imports: [TranslateModule, KpiGridComponent, StatisticsCardComponent],
  template: `
    <app-kpi-grid [cols]="4">
      <app-statistics-card
        tone="cyan"
        icon="notifications"
        [label]="'EVENTS.STAT_TOTAL' | translate"
        [value]="totalCount()"
        [hint]="'EVENTS.STAT_TOTAL_HINT' | translate"
      />
      <app-statistics-card
        tone="orange"
        icon="schedule"
        [label]="'EVENTS.STAT_PENDING' | translate"
        [value]="pendingCount()"
        valueColor="var(--accent-orange)"
      />
      <app-statistics-card
        tone="green"
        icon="check_circle"
        [label]="'EVENTS.STAT_HANDLED' | translate"
        [value]="handledCount()"
        valueColor="var(--accent-green)"
      />
      <app-statistics-card
        tone="purple"
        icon="perm_media"
        [label]="'EVENTS.STAT_MEDIA_PAGE' | translate"
        [value]="withSnapshotCount()"
        [hint]="'EVENTS.STAT_CLIP_HINT' | translate: { count: withClipCount() }"
      />
    </app-kpi-grid>
  `,
})
export class EventListKpiComponent {
  readonly totalCount = input.required<number>();
  readonly pendingCount = input.required<number>();
  readonly handledCount = input.required<number>();
  readonly withSnapshotCount = input.required<number>();
  readonly withClipCount = input.required<number>();
}
