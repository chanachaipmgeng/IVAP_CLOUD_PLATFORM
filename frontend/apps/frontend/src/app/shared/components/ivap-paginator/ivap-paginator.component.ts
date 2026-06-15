import { Component, input, output, viewChild } from '@angular/core';
import { MatPaginator, MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import {
  IVAP_ADMIN_PAGE_SIZE_OPTIONS,
  IVAP_CARD_PAGE_SIZE_OPTIONS,
  IVAP_DEFAULT_PAGE_SIZE_OPTIONS,
} from './ivap-paginator.constants';

export type IvapPaginatorVariant = 'panel' | 'bar' | 'inline';

/**
 * Cyber-themed wrapper around `mat-paginator` — use on all paginated list/table pages.
 *
 * ```html
 * <app-ivap-paginator
 *   [length]="total()"
 *   [pageSize]="pageSize()"
 *   [pageIndex]="pageIndex()"
 *   (page)="onPageChange($event)"
 * />
 * ```
 */
@Component({
  selector: 'app-ivap-paginator',
  standalone: true,
  imports: [MatPaginatorModule],
  template: `
    <div
      class="ivap-paginator-shell"
      [class.ivap-paginator-shell--bar]="variant() === 'bar'"
      [class.ivap-paginator-shell--inline]="variant() === 'inline'"
    >
      <mat-paginator
        [length]="length()"
        [pageSize]="pageSize()"
        [pageIndex]="pageIndex()"
        [pageSizeOptions]="pageSizeOptions()"
        [showFirstLastButtons]="showFirstLastButtons()"
        [hidePageSize]="hidePageSize()"
        [disabled]="disabled()"
        (page)="page.emit($event)"
      />
    </div>
  `,
  styleUrl: './ivap-paginator.component.scss',
})
export class IvapPaginatorComponent {
  /** Exposed for `MatTableDataSource.paginator` wiring (client-side tables). */
  readonly matPaginator = viewChild(MatPaginator);

  length = input(0);
  pageSize = input(20);
  pageIndex = input(0);
  pageSizeOptions = input<number[]>([...IVAP_DEFAULT_PAGE_SIZE_OPTIONS]);
  showFirstLastButtons = input(true);
  hidePageSize = input(false);
  disabled = input(false);
  /** `panel` = glass card; `bar` = table footer strip; `inline` = minimal (no chrome). */
  variant = input<IvapPaginatorVariant>('panel');

  page = output<PageEvent>();
}

export {
  IVAP_ADMIN_PAGE_SIZE_OPTIONS,
  IVAP_CARD_PAGE_SIZE_OPTIONS,
  IVAP_DEFAULT_PAGE_SIZE_OPTIONS,
};
