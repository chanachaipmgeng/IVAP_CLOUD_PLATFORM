import { inject, Injectable } from '@angular/core';
import { MatPaginatorIntl } from '@angular/material/paginator';
import { TranslateService } from '@ngx-translate/core';

/** ngx-translate labels for `mat-paginator` (cyber-themed `app-ivap-paginator`). */
@Injectable({ providedIn: 'root' })
export class IvapPaginatorIntlService extends MatPaginatorIntl {
  private translate = inject(TranslateService);

  constructor() {
    super();
    this.updateLabels();
    this.translate.onLangChange.subscribe(() => this.updateLabels());
  }

  private updateLabels(): void {
    this.itemsPerPageLabel = this.translate.instant('PAGINATOR.ITEMS_PER_PAGE');
    this.nextPageLabel = this.translate.instant('PAGINATOR.NEXT');
    this.previousPageLabel = this.translate.instant('PAGINATOR.PREVIOUS');
    this.firstPageLabel = this.translate.instant('PAGINATOR.FIRST');
    this.lastPageLabel = this.translate.instant('PAGINATOR.LAST');
    this.changes.next();
  }

  override getRangeLabel = (page: number, pageSize: number, length: number): string => {
    if (length === 0 || pageSize === 0) {
      return this.translate.instant('PAGINATOR.RANGE_EMPTY');
    }
    const start = page * pageSize + 1;
    const end = Math.min((page + 1) * pageSize, length);
    return this.translate.instant('PAGINATOR.RANGE', { start, end, length });
  };
}
