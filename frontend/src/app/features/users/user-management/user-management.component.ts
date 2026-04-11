import { Component, inject, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatMenuModule } from '@angular/material/menu';
import { MatDialog } from '@angular/material/dialog';
import { UserService } from '../../../core/services/user.service';
import { ExportService } from '../../../core/services/export.service';
import { UserResponse } from '../../../core/models';
import { TokenService } from '../../../core/services/token.service';
import { UserDialogComponent } from '../user-dialog.component';

@Component({
  selector: 'app-user-management',
  standalone: true,
  imports: [RouterLink, MatTableModule, MatButtonModule, MatIconModule, MatChipsModule, MatMenuModule],
  templateUrl: './user-management.component.html',
})
export class UserManagementComponent implements OnInit {
  private userService = inject(UserService);
  private tokenService = inject(TokenService);
  private exportService = inject(ExportService);
  private dialog = inject(MatDialog);
  users = signal<UserResponse[]>([]);
  total = signal(0);
  displayedColumns = ['full_name', 'email', 'role', 'is_active', 'actions'];

  ngOnInit(): void { this.loadUsers(); }

  loadUsers(): void {
    const companyId = this.tokenService.getCompanyId() ?? undefined;
    this.userService.list({ company_id: companyId }).subscribe({
      next: (data) => { this.users.set(data.items); this.total.set(data.total); },
    });
  }

  openDialog(user?: UserResponse): void {
    this.dialog.open(UserDialogComponent, { width: '500px', data: user ?? null })
      .afterClosed().subscribe((result) => { if (result) this.loadUsers(); });
  }

  exportExcel(): void {
    const data = this.users().map((u) => ({ Name: u.full_name, Email: u.email, Role: u.role, Status: u.is_active ? 'Active' : 'Inactive' }));
    this.exportService.exportToExcel(data, 'users', 'Users');
  }

  exportPDF(): void {
    const columns = ['Name', 'Email', 'Role', 'Status'];
    const rows = this.users().map((u) => [u.full_name, u.email, u.role, u.is_active ? 'Active' : 'Inactive']);
    this.exportService.exportToPDF(columns, rows, 'users', 'User Report');
  }
}
