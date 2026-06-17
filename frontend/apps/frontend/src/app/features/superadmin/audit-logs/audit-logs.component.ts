import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { PageEvent } from '@angular/material/paginator';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatTooltipModule } from '@angular/material/tooltip';
import { DatePipe } from '@angular/common';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import {
  AuditLogEntry,
  SuperadminPlatformService,
} from '../../../core/services/superadmin-platform.service';
import { SideDrawerComponent } from '../../../shared/components/side-drawer/side-drawer.component';
import {
  DataTableToolbarComponent,
  DataTableColumn,
} from '../../../shared/components/data-table-toolbar/data-table-toolbar.component';
import { SkeletonLoaderComponent } from '../../../shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '../../../shared/components/empty-state/empty-state.component';
import { IvapPaginatorComponent } from '../../../shared/components/ivap-paginator/ivap-paginator.component';
import { IVAP_ADMIN_PAGE_SIZE_OPTIONS } from '../../../shared/components/ivap-paginator/ivap-paginator.constants';
import { IvapFormFieldDirective } from '../../../shared/components/ivap-form-field/ivap-form-field.directive';
import { IVAP_FIELD_WIDTH_FULL } from '../../../shared/components/ivap-form-field/ivap-form-field.constants';
import { ExportService } from '../../../core/services/export.service';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';

@Component({
  selector: 'app-audit-logs',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    ReactiveFormsModule,
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatFormFieldModule,
    MatInputModule,
    MatTooltipModule,
    DatePipe,
    TranslateModule,
    SideDrawerComponent,
    DataTableToolbarComponent,
    SkeletonLoaderComponent,
    EmptyStateComponent,
    IvapPaginatorComponent,
    IvapFormFieldDirective,
    PageHeaderComponent,
  ],
  templateUrl: './audit-logs.component.html',
})
export class AuditLogsComponent implements OnInit {
  readonly adminPageSizeOptions = [...IVAP_ADMIN_PAGE_SIZE_OPTIONS];
  readonly fieldWidthFull = IVAP_FIELD_WIDTH_FULL;
  private platform = inject(SuperadminPlatformService);
  private fb = inject(FormBuilder);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private exportService = inject(ExportService);

  filterForm = this.fb.group({
    company_id: [''],
    user_id: [''],
    action: [''],
    resource_type: [''],
  });

  readonly tableId = 'audit-logs';
  readonly tableColumns: DataTableColumn[] = [
    { id: 'created_at', labelKey: 'AUDIT.COL_TIME', required: true },
    { id: 'action', labelKey: 'AUDIT.COL_ACTION' },
    { id: 'resource_type', labelKey: 'AUDIT.COL_RESOURCE' },
    { id: 'resource_id', labelKey: 'AUDIT.COL_RESOURCE_ID' },
    { id: 'company_id', labelKey: 'AUDIT.COL_COMPANY' },
    { id: 'user_id', labelKey: 'AUDIT.COL_USER' },
    { id: 'detail', labelKey: 'AUDIT.COL_DETAIL' },
    { id: 'view', labelKey: 'COMMON.ACTIONS', required: true },
  ];
  visibleColumns = signal<string[]>([
    'created_at',
    'action',
    'resource_type',
    'resource_id',
    'company_id',
    'user_id',
    'detail',
    'view',
  ]);
  displayedColumns = computed(() => {
    const v = this.visibleColumns();
    const base = [
      'created_at',
      'action',
      'resource_type',
      'resource_id',
      'company_id',
      'user_id',
      'detail',
      'view',
    ];
    if (!v.length) return base;
    return base.filter((id) => v.includes(id) || id === 'created_at' || id === 'view');
  });
  items = signal<AuditLogEntry[]>([]);
  total = signal(0);
  pageSize = 50;
  pageIndex = signal(0);
  loading = signal(false);

  detailOpen = signal(false);
  selectedRow = signal<AuditLogEntry | null>(null);

  ngOnInit(): void {
    this.fetch();
  }

  fetch(): void {
    this.loading.set(true);
    const f = this.filterForm.getRawValue();
    this.platform
      .listAuditLogs({
        skip: this.pageIndex() * this.pageSize,
        limit: this.pageSize,
        company_id: f.company_id?.trim() || undefined,
        user_id: f.user_id?.trim() || undefined,
        action: f.action?.trim() || undefined,
        resource_type: f.resource_type?.trim() || undefined,
      })
      .subscribe({
        next: (res) => {
          this.items.set(res.items);
          this.total.set(res.total);
          this.loading.set(false);
        },
        error: (err) => {
          this.toastr.error(
            err.error?.detail || this.translate.instant('TOAST.ERROR'),
            this.translate.instant('TOAST.ERROR'),
          );
          this.loading.set(false);
        },
      });
  }

  applyFilters(): void {
    this.pageIndex.set(0);
    this.fetch();
  }

  onPage(ev: PageEvent): void {
    this.pageIndex.set(ev.pageIndex);
    this.pageSize = ev.pageSize;
    this.fetch();
  }

  openDetail(row: AuditLogEntry): void {
    this.selectedRow.set(row);
    this.detailOpen.set(true);
  }

  closeDetail(): void {
    this.detailOpen.set(false);
  }

  detailPreview(d: Record<string, unknown> | null): string {
    if (!d || Object.keys(d).length === 0) return '—';
    try {
      const s = JSON.stringify(d);
      return s.length > 80 ? `${s.slice(0, 80)}…` : s;
    } catch {
      return '—';
    }
  }

  formatDetail(d: Record<string, unknown> | null): string {
    if (!d || Object.keys(d).length === 0) return '—';
    try {
      return JSON.stringify(d, null, 2);
    } catch {
      return String(d);
    }
  }

  exportCsv(): void {
    const rows = this.items();
    if (!rows.length) {
      this.toastr.warning(this.translate.instant('AUDIT.EXPORT_EMPTY'), this.translate.instant('TOAST.WARNING'));
      return;
    }
    const data = rows.map((r) => ({
      [this.translate.instant('AUDIT.COL_TIME')]: r.created_at,
      [this.translate.instant('AUDIT.COL_ACTION')]: r.action,
      [this.translate.instant('AUDIT.COL_RESOURCE')]: r.resource_type,
      [this.translate.instant('AUDIT.COL_RESOURCE_ID')]: r.resource_id,
      [this.translate.instant('AUDIT.COL_COMPANY')]: r.company_id ?? '',
      [this.translate.instant('AUDIT.COL_USER')]: r.user_id ?? '',
      [this.translate.instant('AUDIT.COL_DETAIL')]: r.detail ? JSON.stringify(r.detail) : '',
    }));
    this.exportService.exportToCsv(data, `audit_logs_${new Date().toISOString().slice(0, 10)}`);
  }

  async copyDetail(d: Record<string, unknown> | null): Promise<void> {
    try {
      await navigator.clipboard.writeText(this.formatDetail(d));
      this.toastr.success(this.translate.instant('COMMON.COPIED'));
    } catch {
      /* ignore */
    }
  }
}
