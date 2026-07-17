import { Component, input } from '@angular/core';

/** Responsive grid wrapper for `app-statistics-card` (matches dashboard KPI row). */
@Component({
  selector: 'app-kpi-grid',
  standalone: true,
  template: `<div class="ivap-kpi-grid" [attr.data-cols]="cols()"><ng-content /></div>`,
  styleUrl: './kpi-grid.component.scss',
})
export class KpiGridComponent {
  /** Max columns at `lg+` breakpoint (1–5). */
  readonly cols = input<1 | 2 | 3 | 4 | 5>(4);
}
