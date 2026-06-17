import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { MatMenuModule } from '@angular/material/menu';
import { MatTooltipModule } from '@angular/material/tooltip';
import { PageEvent } from '@angular/material/paginator';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatDialog } from '@angular/material/dialog';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { APP_M3_DIALOG_DEFAULTS } from '../../../core/dialog/app-dialog-defaults';
import { CompanyService } from '../../../core/services/company.service';
import { SuperadminPlatformService } from '../../../core/services/superadmin-platform.service';
import { UserService } from '../../../core/services/user.service';
import { CompanyResponse, PlatformUserResponse, UserDialogData } from '../../../core/models';
// UserDialog + FaceEnrollDialog dynamically imported at their open sites.
import {
  DataTableToolbarComponent,
  DataTableColumn,
} from '../../../shared/components/data-table-toolbar/data-table-toolbar.component';
import {
  ConfirmDialogComponent,
  ConfirmDialogData,
} from '../../../shared/components/confirm-dialog/confirm-dialog.component';
import { IvapPaginatorComponent } from '../../../shared/components/ivap-paginator/ivap-paginator.component';
import { SkeletonLoaderComponent } from '../../../shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '../../../shared/components/empty-state/empty-state.component';
import { IVAP_ADMIN_PAGE_SIZE_OPTIONS } from '../../../shared/components/ivap-paginator/ivap-paginator.constants';
import { IvapFormFieldDirective } from '../../../shared/components/ivap-form-field/ivap-form-field.directive';
import {
  IVAP_FIELD_WIDTH_PLATFORM_COMPANY,
  IVAP_FIELD_WIDTH_PLATFORM_ROLE,
  IVAP_FIELD_WIDTH_PLATFORM_SEARCH,
} from '../../../shared/components/ivap-form-field/ivap-form-field.constants';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';

@Component({
  selector: 'app-platform-users',
  standalone: true,
  host: {
    class: 'ivap-m3-native block',
  },
  imports: [
    ReactiveFormsModule,
    MatTableModule,
    MatButtonModule,
    MatIconModule,
    MatChipsModule,
    MatMenuModule,
    MatTooltipModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    TranslateModule,
    DataTableToolbarComponent,
    IvapPaginatorComponent,
    IvapFormFieldDirective,
    SkeletonLoaderComponent,
    EmptyStateComponent,
    PageHeaderComponent,
  ],
  templateUrl: './platform-users.component.html',
})
export class PlatformUsersComponent implements OnInit {
  readonly adminPageSizeOptions = [...IVAP_ADMIN_PAGE_SIZE_OPTIONS];
  readonly fieldWidthCompany = IVAP_FIELD_WIDTH_PLATFORM_COMPANY;
  readonly fieldWidthRole = IVAP_FIELD_WIDTH_PLATFORM_ROLE;
  readonly fieldWidthSearch = IVAP_FIELD_WIDTH_PLATFORM_SEARCH;
  private fb = inject(FormBuilder);
  private platform = inject(SuperadminPlatformService);
  private companyService = inject(CompanyService);
  private userService = inject(UserService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private router = inject(Router);

  companies = signal<CompanyResponse[]>([]);
  users = signal<PlatformUserResponse[]>([]);
  total = signal(0);
  pageSize = 25;
  pageIndex = signal(0);
  loading = signal(false);
  /** True when the last fetch failed — inline error+retry vs empty state. */
  loadError = signal(false);

  filterForm = this.fb.nonNullable.group({
    company_id: [''],
    role: [''],
    q: [''],
  });

  readonly tableId = 'platform-users';
  readonly tableColumns: DataTableColumn[] = [
    { id: 'full_name', labelKey: 'USERS.FULL_NAME', required: true },
    { id: 'email', labelKey: 'USERS.EMAIL' },
    { id: 'role', labelKey: 'USERS.ROLE' },
    { id: 'company_name', labelKey: 'COMPANY_MGMT.COL_COMPANY' },
    { id: 'face_status', labelKey: 'USERS.FACE_ENROLLMENT' },
    { id: 'is_active', labelKey: 'COMMON.STATUS' },
    { id: 'actions', labelKey: 'COMMON.ACTIONS', required: true },
  ];
  visibleColumns = signal<string[]>([
    'full_name',
    'email',
    'role',
    'company_name',
    'face_status',
    'is_active',
    'actions',
  ]);
  displayedColumns = computed(() => {
    const v = this.visibleColumns();
    const base = ['full_name', 'email', 'role', 'company_name', 'face_status', 'is_active', 'actions'];
    if (!v.length) return base;
    return base.filter((id) => v.includes(id) || id === 'full_name' || id === 'actions');
  });

  ngOnInit(): void {
    this.companyService.list({ skip: 0, limit: 500 }).subscribe({
      next: (c) => this.companies.set(c),
      error: (err) =>
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR')),
    });
    this.fetch();
  }

  fetch(): void {
    this.loading.set(true);
    this.loadError.set(false);
    const f = this.filterForm.getRawValue();
    this.platform
      .listPlatformUsers({
        skip: this.pageIndex() * this.pageSize,
        limit: this.pageSize,
        company_id: f.company_id?.trim() || undefined,
        role: f.role?.trim() || undefined,
        q: f.q?.trim() || undefined,
      })
      .subscribe({
        next: (res) => {
          this.users.set(res.items);
          this.total.set(res.total);
          this.loading.set(false);
        },
        error: (err) => {
          this.loading.set(false);
          this.loadError.set(true);
          this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
        },
      });
  }

  onPage(ev: PageEvent): void {
    this.pageIndex.set(ev.pageIndex);
    this.pageSize = ev.pageSize;
    this.fetch();
  }

  applyFilters(): void {
    this.pageIndex.set(0);
    this.fetch();
  }

  goTenantUsers(companyId: string | null | undefined): void {
    if (!companyId) return;
    void this.router.navigate(['/app', 'users'], { queryParams: { company_id: companyId } });
  }

  async openDialog(user?: PlatformUserResponse): Promise<void> {
    const companyId =
      user?.company_id?.trim() ||
      this.filterForm.getRawValue().company_id?.trim() ||
      null;
    if (!user && !companyId) {
      this.toastr.warning(this.translate.instant('SUPERADMIN.COMPANY_FILTER_WARN'));
      return;
    }
    const data: UserDialogData = { user: user ?? null, companyId };
    const { UserDialogComponent } = await import('../../users/user-dialog.component');
    this.dialog
      .open(UserDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data })
      .afterClosed()
      .subscribe((result) => {
        if (result) this.fetch();
      });
  }

  async openFaceEnroll(user: PlatformUserResponse): Promise<void> {
    const { FaceEnrollDialogComponent } = await import('../../users/face-enroll-dialog.component');
    this.dialog
      .open(FaceEnrollDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data: user })
      .afterClosed()
      .subscribe((result) => {
        if (result) this.fetch();
      });
  }

  openFaceFullPage(user: PlatformUserResponse): void {
    const q = this.facePageQueryParams(user);
    void this.router.navigate(['/app', 'users', user.id, 'face'], { queryParams: q });
  }

  private facePageQueryParams(user: PlatformUserResponse): Record<string, string> {
    const cid = user.company_id?.trim();
    return cid ? { company_id: cid } : {};
  }

  clearFaceEmbedding(user: PlatformUserResponse): void {
    const data: ConfirmDialogData = {
      title: this.translate.instant('CONFIRM_DIALOG.CLEAR_FACE_TITLE'),
      message: this.translate.instant('CONFIRM_DIALOG.CLEAR_FACE_MESSAGE'),
      confirmText: this.translate.instant('CONFIRM_DIALOG.BTN_REMOVE'),
      cancelText: this.translate.instant('CONFIRM_DIALOG.BTN_CANCEL'),
      color: 'warn',
      icon: 'face_retouching_off',
    };
    this.dialog
      .open(ConfirmDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data })
      .afterClosed()
      .subscribe((confirmed) => {
        if (!confirmed) return;
        this.userService.clearFace(user.id).subscribe({
          next: () => {
            this.toastr.success(
              this.translate.instant('TOAST.FACE_CLEARED'),
              this.translate.instant('TOAST.SUCCESS'),
            );
            this.fetch();
          },
          error: (err) =>
            this.toastr.error(
              err.error?.detail || this.translate.instant('TOAST.FACE_CLEAR_FAIL'),
              this.translate.instant('TOAST.ERROR'),
            ),
        });
      });
  }

  deactivateUser(id: string): void {
    const data: ConfirmDialogData = {
      title: this.translate.instant('CONFIRM_DIALOG.DEACTIVATE_USER_TITLE'),
      message: this.translate.instant('CONFIRM_DIALOG.DEACTIVATE_USER_MESSAGE'),
      confirmText: this.translate.instant('CONFIRM_DIALOG.BTN_DEACTIVATE'),
      cancelText: this.translate.instant('CONFIRM_DIALOG.BTN_CANCEL'),
      color: 'warn',
      icon: 'person_off',
    };
    this.dialog
      .open(ConfirmDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data })
      .afterClosed()
      .subscribe((confirmed) => {
        if (!confirmed) return;
        this.userService.deactivate(id).subscribe({
          next: () => {
            this.toastr.success(
              this.translate.instant('TOAST.USER_DEACTIVATED'),
              this.translate.instant('TOAST.SUCCESS'),
            );
            this.fetch();
          },
          error: (err) =>
            this.toastr.error(
              err.error?.detail || this.translate.instant('TOAST.USER_DEACTIVATE_FAIL'),
              this.translate.instant('TOAST.ERROR'),
            ),
        });
      });
  }

  roleLabel(user: PlatformUserResponse): string {
    return user.assigned_role_name?.trim() || user.assigned_role_code?.trim() || user.role;
  }

  roleCode(user: PlatformUserResponse): string {
    return user.assigned_role_code?.trim() || user.role;
  }

  roleChipStyle(user: PlatformUserResponse): { background: string; color: string; border: string } {
    const code = this.roleCode(user);
    if (code === 'company_admin') {
      return {
        background: 'rgba(139,92,246,0.1)',
        color: 'var(--accent-purple)',
        border: '1px solid rgba(139,92,246,0.2)',
      };
    }
    if (code === 'superadmin') {
      return {
        background: 'rgba(251,191,36,0.08)',
        color: '#fbbf24',
        border: '1px solid rgba(251,191,36,0.2)',
      };
    }
    if (code === 'user') {
      return {
        background: 'rgba(100,116,139,0.1)',
        color: 'var(--text-muted)',
        border: '1px solid rgba(100,116,139,0.2)',
      };
    }
    return {
      background: 'rgba(34,211,238,0.08)',
      color: 'var(--accent-cyan)',
      border: '1px solid rgba(34,211,238,0.25)',
    };
  }

}
