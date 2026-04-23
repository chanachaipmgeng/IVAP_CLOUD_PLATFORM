import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { Router } from '@angular/router';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatMenuModule } from '@angular/material/menu';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { APP_DIALOG_DEFAULTS } from '../../../core/dialog/app-dialog-defaults';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { CompanyService } from '../../../core/services/company.service';
import { CompanyResponse } from '../../../core/models';
import { CompanyDialogComponent } from './company-dialog.component';
import { CompanyUsageDialogComponent } from './company-usage-dialog.component';
import { DatePipe } from '@angular/common';

@Component({
  selector: 'app-company-management',
  standalone: true,
  imports: [
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatChipsModule,
    MatMenuModule,
    MatTooltipModule,
    TranslateModule,
    DatePipe,
  ],
  templateUrl: './company-management.component.html',
})
export class CompanyManagementComponent implements OnInit {
  private companyService = inject(CompanyService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private router = inject(Router);
  companies = signal<CompanyResponse[]>([]);
  displayedColumns = ['name', 'slug', 'is_active', 'created_at', 'actions'];

  activeCount = computed(() => this.companies().filter(c => c.is_active).length);

  ngOnInit(): void { this.loadCompanies(); }

  loadCompanies(): void {
    this.companyService.list().subscribe({
      next: (data) => this.companies.set(data),
      error: (err) => {
        console.error('Failed to load companies', err);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  openDialog(company?: CompanyResponse): void {
    this.dialog.open(CompanyDialogComponent, { ...APP_DIALOG_DEFAULTS, data: company ?? null })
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

  openUsageDialog(company: CompanyResponse): void {
    this.dialog.open(CompanyUsageDialogComponent, {
      ...APP_DIALOG_DEFAULTS,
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
