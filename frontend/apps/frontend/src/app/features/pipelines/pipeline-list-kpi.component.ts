import { Component, input, output } from '@angular/core';
import { MatTooltipModule } from '@angular/material/tooltip';
import { TranslateModule } from '@ngx-translate/core';
import { KpiGridComponent } from '@app/shared/components/kpi-grid/kpi-grid.component';
import { StatisticsCardComponent } from '@app/shared/components/statistics-card/statistics-card.component';

/** Presentational KPI strip for the pipelines list (Running / Stopped / Error / Total). */
@Component({
  selector: 'app-pipeline-list-kpi',
  standalone: true,
  imports: [TranslateModule, MatTooltipModule, KpiGridComponent, StatisticsCardComponent],
  template: `
    <app-kpi-grid [cols]="4" class="flex-1 min-w-0">
      <button
        type="button"
        class="ivap-kpi-filter-btn"
        [attr.aria-pressed]="activeStatus() === 'running'"
        [matTooltip]="'PIPELINES.STAT_FILTER_RUNNING' | translate"
        (click)="statusClick.emit('running')"
      >
        <app-statistics-card
          tone="green"
          icon="play_circle"
          [label]="'PIPELINES.RUNNING' | translate"
          [value]="runningCount()"
          valueColor="var(--accent-green)"
        />
      </button>
      <button
        type="button"
        class="ivap-kpi-filter-btn"
        [attr.aria-pressed]="activeStatus() === 'stopped'"
        [matTooltip]="'PIPELINES.STAT_FILTER_STOPPED' | translate"
        (click)="statusClick.emit('stopped')"
      >
        <app-statistics-card
          tone="cyan"
          icon="pause_circle"
          [label]="'PIPELINES.STOPPED' | translate"
          [value]="stoppedCount()"
        />
      </button>
      <button
        type="button"
        class="ivap-kpi-filter-btn"
        [attr.aria-pressed]="activeStatus() === 'error'"
        [matTooltip]="'PIPELINES.STAT_FILTER_ERROR' | translate"
        (click)="statusClick.emit('error')"
      >
        <app-statistics-card
          tone="red"
          icon="error_outline"
          [label]="'PIPELINES.ERROR' | translate"
          [value]="errorCount()"
          valueColor="var(--accent-red)"
        />
      </button>
      <app-statistics-card
        tone="purple"
        icon="account_tree"
        [label]="'PIPELINES.STAT_TOTAL' | translate"
        [value]="totalCount()"
        [hint]="'PIPELINES.STAT_TOTAL_HINT' | translate"
      />
    </app-kpi-grid>
  `,
})
export class PipelineListKpiComponent {
  readonly runningCount = input.required<number>();
  readonly stoppedCount = input.required<number>();
  readonly errorCount = input.required<number>();
  readonly totalCount = input.required<number>();
  readonly activeStatus = input<'all' | 'running' | 'stopped' | 'error'>('all');
  readonly statusClick = output<'running' | 'stopped' | 'error'>();
}
