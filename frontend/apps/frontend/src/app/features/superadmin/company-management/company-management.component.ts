import { AfterViewInit, Component, computed, inject, OnInit, signal, ViewChild } from '@angular/core';
import { Router } from '@angular/router';
import { MatTableModule, MatTableDataSource } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatMenuModule } from '@angular/material/menu';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { CompanyService } from '@app/core/services/company.service';
import { CompanyResponse } from '@app/core/models';
// Dialogs dynamically imported at their open sites (kept out of the page chunk).
import { DatePipe } from '@angular/common';
import {
  DataTableToolbarComponent,
  DataTableColumn,
} from '@app/shared/components/data-table-toolbar/data-table-toolbar.component';
import { SkeletonLoaderComponent } from '@app/shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '@app/shared/components/empty-state/empty-state.component';
import { IvapPaginatorComponent } from '@app/shared/components/ivap-paginator/ivap-paginator.component';
import { IVAP_ADMIN_PAGE_SIZE_OPTIONS } from '@app/shared/components/ivap-paginator/ivap-paginator.constants';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';
import { KpiGridComponent } from '@app/shared/components/kpi-grid/kpi-grid.component';
import { StatisticsCardComponent } from '@app/shared/components/statistics-card/statistics-card.component';

@Component({
  selector: 'app-company-management',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatChipsModule,
    MatMenuModule,
    MatTooltipModule,
    TranslateModule,
    DatePipe,
    DataTableToolbarComponent,
    SkeletonLoaderComponent,
    EmptyStateComponent,
    IvapPaginatorComponent,
    PageHeaderComponent,
    KpiGridComponent,
    StatisticsCardComponent,
  ],
  templateUrl: './company-management.component.html',
})
export class CompanyManagementComponent implements OnInit, AfterViewInit {
  private companyService = inject(CompanyService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private router = inject(Router);
  readonly adminPageSizeOptions = [...IVAP_ADMIN_PAGE_SIZE_OPTIONS];

  companies = signal<CompanyResponse[]>([]);
  dataSource = new MatTableDataSource<CompanyResponse>([]);
  @ViewChild('companyPaginator') private companyPaginatorWrap?: IvapPaginatorComponent;
  loading = signal(false);
  /** True when the last company fetch failed — inline error+retry vs empty. */
  loadError = signal(false);
  readonly tableId = 'companies';
  readonly tableColumns: DataTableColumn[] = [
    { id: 'name', labelKey: 'COMPANY_MGMT.COL_COMPANY', required: true },
    { id: 'slug', labelKey: 'COMPANY_MGMT.COL_SLUG' },
    { id: 'is_active', labelKey: 'COMPANY_MGMT.COL_STATUS' },
    { id: 'created_at', labelKey: 'COMPANY_MGMT.COL_CREATED' },
    { id: 'actions', labelKey: 'COMMON.ACTIONS', required: true },
  ];
  visibleColumns = signal<string[]>(['name', 'slug', 'is_active', 'created_at', 'actions']);
  displayedColumns = computed(() => {
    const v = this.visibleColumns();
    const base = ['name', 'slug', 'is_active', 'created_at', 'actions'];
    if (!v.length) return base;
    return base.filter((id) => v.includes(id) || id === 'name' || id === 'actions');
  });

  activeCount = computed(() => this.companies().filter(c => c.is_active).length);

  ngOnInit(): void {
    this.loadCompanies();
  }

  ngAfterViewInit(): void {
    this.wireClientPaginator();
  }

  private wireClientPaginator(): void {
    const inner = this.companyPaginatorWrap?.matPaginator();
    if (inner) {
      this.dataSource.paginator = inner;
    }
  }

  loadCompanies(): void {
    this.loading.set(true);
    this.loadError.set(false);
    this.companyService.list({ skip: 0, limit: 500 }).subscribe({
      next: (data) => {
        this.companies.set(data);
        this.dataSource.data = data;
        this.wireClientPaginator();
        this.loading.set(false);
      },
      error: (err) => {
        this.loading.set(false);
        this.loadError.set(true);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  async openDialog(company?: CompanyResponse): Promise<void> {
    const { CompanyDialogComponent } = await import('./company-dialog.component');
    this.dialog.open(CompanyDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data: company ?? null })
      .afterClosed().subscribe((result) => { if (result) this.loadCompanies(); });
  }

  goTenantUsers(companyId: string): void {
    void this.router.navigate(['/app', 'users'], { queryParams: { company_id: companyId } });
  }

  goTenantDashboard(companyId: string): void {
    void this.router.navigate(['/app', 'dashboard'], { queryParams: { company_id: companyId } });
  }

  goTenantAiModels(companyId: string): void {
    void this.router.navigate(['/app', 'ai-models'], { queryParams: { company_id: companyId } });
  }

  async openUsageDialog(company: CompanyResponse): Promise<void> {
    const { CompanyUsageDialogComponent } = await import('./company-usage-dialog.component');
    this.dialog.open(CompanyUsageDialogComponent, {
      ...APP_M3_DIALOG_DEFAULTS,
      data: { companyId: company.id, companyName: company.name },
    });
  }

  toggleActive(company: CompanyResponse): void {
    this.companyService.update(company.id, { is_active: !company.is_active }).subscribe({
      next: () => {
        this.toastr.success(company.is_active ? this.translate.instant('SUPERADMIN.COMPANY_SUSPENDED') : this.translate.instant('SUPERADMIN.COMPANY_ACTIVATED'), this.translate.instant('TOAST.SUCCESS'));
        this.loadCompanies();
      },
      error: (err) => this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR')),
    });
  }
}
