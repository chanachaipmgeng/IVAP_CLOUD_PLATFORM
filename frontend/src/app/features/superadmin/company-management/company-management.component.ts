import { Component, inject, OnInit } from '@angular/core';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatDialog } from '@angular/material/dialog';
import { CompanyService } from '../../../core/services/company.service';
import { CompanyResponse } from '../../../core/models';
import { CompanyDialogComponent } from './company-dialog.component';
import { DatePipe } from '@angular/common';

@Component({
  selector: 'app-company-management',
  standalone: true,
  imports: [MatTableModule, MatButtonModule, MatIconModule, MatChipsModule, DatePipe],
  templateUrl: './company-management.component.html',
})
export class CompanyManagementComponent implements OnInit {
  private companyService = inject(CompanyService);
  private dialog = inject(MatDialog);
  companies: CompanyResponse[] = [];
  displayedColumns = ['name', 'slug', 'is_active', 'created_at', 'actions'];

  get activeCount(): number {
    return this.companies.filter(c => c.is_active).length;
  }

  ngOnInit(): void { this.loadCompanies(); }

  loadCompanies(): void {
    this.companyService.list().subscribe({ next: (data) => (this.companies = data) });
  }

  openDialog(company?: CompanyResponse): void {
    this.dialog.open(CompanyDialogComponent, { width: '500px', data: company ?? null })
      .afterClosed().subscribe((result) => { if (result) this.loadCompanies(); });
  }
}
