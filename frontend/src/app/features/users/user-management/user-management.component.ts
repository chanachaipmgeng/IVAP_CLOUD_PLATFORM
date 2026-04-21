import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatMenuModule } from '@angular/material/menu';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatDialog } from '@angular/material/dialog';
import { ToastrService } from 'ngx-toastr';
import { APP_DIALOG_DEFAULTS } from '../../../core/dialog/app-dialog-defaults';
import { UserService } from '../../../core/services/user.service';
import { ExportService } from '../../../core/services/export.service';
import { UserResponse } from '../../../core/models';
import { TokenService } from '../../../core/services/token.service';
import { UserDialogComponent } from '../user-dialog.component';
import { FaceEnrollDialogComponent } from '../face-enroll-dialog.component';

@Component({
  selector: 'app-user-management',
  standalone: true,
  imports: [MatTableModule, MatButtonModule, MatIconModule, MatChipsModule, MatMenuModule, MatTooltipModule],
  templateUrl: './user-management.component.html',
})
export class UserManagementComponent implements OnInit {
  private userService = inject(UserService);
  private tokenService = inject(TokenService);
  private exportService = inject(ExportService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private router = inject(Router);
  private route = inject(ActivatedRoute);
  private destroyRef = inject(DestroyRef);

  /** Tenant scope: company_admin uses JWT; superadmin uses ``?company_id=`` from Companies. */
  companyContextId = signal<string | undefined>(undefined);

  users = signal<UserResponse[]>([]);
  total = signal(0);
  displayedColumns = ['full_name', 'email', 'role', 'face_status', 'is_active', 'actions'];

  ngOnInit(): void {
    this.route.queryParamMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((pm) => {
      const q = pm.get('company_id')?.trim();
      const role = this.tokenService.getRole();
      const fromToken = this.tokenService.getCompanyId()?.trim() || undefined;
      const id =
        role === 'superadmin'
          ? q || undefined
          : fromToken ?? (q || undefined);
      this.companyContextId.set(id);
      this.loadUsers();
    });
  }

  loadUsers(): void {
    const companyId = this.companyContextId();
    if (!companyId) {
      this.users.set([]);
      this.total.set(0);
      return;
    }
    this.userService.list({ company_id: companyId }).subscribe({
      next: (data) => {
        this.users.set(data.items);
        this.total.set(data.total);
      },
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to load users', 'Error'),
    });
  }

  deactivateUser(id: string): void {
    if (!confirm('Are you sure you want to deactivate this user?')) return;
    this.userService.deactivate(id).subscribe({
      next: () => { this.toastr.success('User deactivated', 'Success'); this.loadUsers(); },
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to deactivate user', 'Error'),
    });
  }

  openDialog(user?: UserResponse): void {
    this.dialog
      .open(UserDialogComponent, {
        ...APP_DIALOG_DEFAULTS,
        data: { user: user ?? null, companyId: this.companyContextId() ?? null },
      })
      .afterClosed()
      .subscribe((result) => {
        if (result) this.loadUsers();
      });
  }

  openFaceEnroll(user: UserResponse): void {
    this.dialog.open(FaceEnrollDialogComponent, { ...APP_DIALOG_DEFAULTS, data: user })
      .afterClosed().subscribe((result) => { if (result) this.loadUsers(); });
  }

  openFaceFullPage(user: UserResponse): void {
    const q = this.facePageQueryParams(user);
    void this.router.navigate(['/app', 'users', user.id, 'face'], { queryParams: q });
  }

  /** Superadmin must keep ``company_id`` on face routes so tenantGuard allows the page. */
  private facePageQueryParams(user: UserResponse): Record<string, string> {
    if (this.tokenService.getRole() !== 'superadmin') {
      return {};
    }
    const cid = user.company_id?.trim() || this.companyContextId()?.trim();
    return cid ? { company_id: cid } : {};
  }

  clearFaceEmbedding(user: UserResponse): void {
    if (!confirm('Remove stored face embedding for this user? They will no longer match until re-enrolled.')) {
      return;
    }
    this.userService.clearFace(user.id).subscribe({
      next: () => {
        this.toastr.success('Face enrollment cleared', 'Success');
        this.loadUsers();
      },
      error: (err) => this.toastr.error(err.error?.detail || 'Failed to clear face data', 'Error'),
    });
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

  superadminManagingCompany(): boolean {
    return this.tokenService.getRole() === 'superadmin' && !!this.companyContextId();
  }
}
