import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, FormControl, ReactiveFormsModule } from '@angular/forms';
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
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { CompanyService } from '@app/core/services/company.service';
import { SuperadminPlatformService } from '@app/core/services/superadmin-platform.service';
import { UserService } from '@app/core/services/user.service';
import { CompanyResponse, PlatformUserResponse, UserDialogData, UserResponse } from '@app/core/models';
import {
  DataTableToolbarComponent,
  DataTableColumn,
} from '@app/shared/components/data-table-toolbar/data-table-toolbar.component';
import {
  ConfirmDialogComponent,
  ConfirmDialogData,
} from '@app/shared/components/confirm-dialog/confirm-dialog.component';
import { IvapPaginatorComponent } from '@app/shared/components/ivap-paginator/ivap-paginator.component';
import { SkeletonLoaderComponent } from '@app/shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '@app/shared/components/empty-state/empty-state.component';
import { IVAP_ADMIN_PAGE_SIZE_OPTIONS } from '@app/shared/components/ivap-paginator/ivap-paginator.constants';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import {
  IVAP_FIELD_WIDTH_PLATFORM_COMPANY,
  IVAP_FIELD_WIDTH_PLATFORM_ROLE,
  IVAP_FIELD_WIDTH_PLATFORM_SEARCH,
} from '@app/shared/components/ivap-form-field/ivap-form-field.constants';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';
import { KpiGridComponent } from '@app/shared/components/kpi-grid/kpi-grid.component';
import { StatisticsCardComponent } from '@app/shared/components/statistics-card/statistics-card.component';
import { UserDetailDrawerComponent } from '@app/shared/components/user-detail-drawer/user-detail-drawer.component';
import { userAvatarUrl, userInitials } from '@app/core/utils/user-avatar-url';

type PlatformStatusFilter = 'all' | 'active' | 'inactive' | 'face_enrolled' | 'platform_admin';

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
    KpiGridComponent,
    StatisticsCardComponent,
    UserDetailDrawerComponent,
  ],
  templateUrl: './platform-users.component.html',
})
export class PlatformUsersComponent implements OnInit {
  readonly adminPageSizeOptions = [...IVAP_ADMIN_PAGE_SIZE_OPTIONS];
  readonly fieldWidthCompany = IVAP_FIELD_WIDTH_PLATFORM_COMPANY;
  readonly fieldWidthRole = IVAP_FIELD_WIDTH_PLATFORM_ROLE;
  readonly fieldWidthSearch = IVAP_FIELD_WIDTH_PLATFORM_SEARCH;
  readonly roleLabelBound = (u: UserResponse): string => this.roleLabel(u as PlatformUserResponse);
  readonly roleChipStyleBound = (u: UserResponse): { background: string; color: string; border: string } =>
    this.roleChipStyle(u as PlatformUserResponse);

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
  loadError = signal(false);
  drawerOpen = signal(false);
  selectedUser = signal<PlatformUserResponse | null>(null);
  statusFilter = new FormControl<PlatformStatusFilter>('all', { nonNullable: true });

  filterForm = this.fb.nonNullable.group({
    company_id: [''],
    role: [''],
    q: [''],
  });

  readonly tableId = 'platform-users';
  readonly tableColumns: DataTableColumn[] = [
    { id: 'avatar', labelKey: 'USERS.AVATAR', required: true },
    { id: 'full_name', labelKey: 'USERS.FULL_NAME', required: true },
    { id: 'email', labelKey: 'USERS.EMAIL' },
    { id: 'role', labelKey: 'USERS.ROLE' },
    { id: 'company_name', labelKey: 'COMPANY_MGMT.COL_COMPANY' },
    { id: 'face_status', labelKey: 'USERS.FACE_ENROLLMENT' },
    { id: 'is_active', labelKey: 'COMMON.STATUS' },
    { id: 'actions', labelKey: 'COMMON.ACTIONS', required: true },
  ];
  visibleColumns = signal<string[]>([
    'avatar',
    'full_name',
    'email',
    'role',
    'company_name',
    'face_status',
    'is_active',
    'actions',
  ]);

  readonly filteredUsers = computed(() => {
    const filter = this.statusFilter.value;
    const rows = this.users();
    if (filter === 'active') return rows.filter((u) => u.is_active);
    if (filter === 'inactive') return rows.filter((u) => !u.is_active);
    if (filter === 'face_enrolled') return rows.filter((u) => u.has_face_enrolled);
    if (filter === 'platform_admin') return rows.filter((u) => !u.company_id);
    return rows;
  });

  displayedColumns = computed(() => {
    const v = this.visibleColumns();
    const base = ['avatar', 'full_name', 'email', 'role', 'company_name', 'face_status', 'is_active', 'actions'];
    if (!v.length) return base;
    return base.filter((id) => v.includes(id) || id === 'avatar' || id === 'full_name' || id === 'actions');
  });

  readonly statActive = computed(() => this.users().filter((u) => u.is_active).length);
  readonly statInactive = computed(() => this.users().filter((u) => !u.is_active).length);
  readonly statFace = computed(() => this.users().filter((u) => u.has_face_enrolled).length);
  readonly statPlatform = computed(() => this.users().filter((u) => !u.company_id).length);

  ngOnInit(): void {
    this.companyService.list({ skip: 0, limit: 500 }).subscribe({
      next: (c) => this.companies.set(c),
      error: (err) =>
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR')),
    });
    this.statusFilter.valueChanges.subscribe(() => this.closeDrawer());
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
          const sel = this.selectedUser();
          if (sel) {
            const updated = res.items.find((u) => u.id === sel.id);
            if (updated) this.selectedUser.set(updated);
          }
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
    this.closeDrawer();
    this.fetch();
  }

  openUser(row: PlatformUserResponse): void {
    this.selectedUser.set(row);
    this.drawerOpen.set(true);
  }

  closeDrawer(): void {
    this.drawerOpen.set(false);
  }

  drawerCompanyName(user: PlatformUserResponse | null): string | null {
    if (!user) return null;
    if (!user.company_id) return this.translate.instant('PLATFORM_USERS.NO_TENANT');
    return user.company_name?.trim() || '—';
  }

  avatarUrl(user: PlatformUserResponse): string | null {
    return userAvatarUrl(user);
  }

  initials(name: string): string {
    return userInitials(name);
  }

  goTenantUsers(companyId: string | null | undefined): void {
    if (!companyId) return;
    void this.router.navigate(['/app', 'users'], { queryParams: { company_id: companyId } });
  }

  async openDialog(
    user?: PlatformUserResponse,
    createAccountType?: 'tenant' | 'platform',
  ): Promise<void> {
    const data: UserDialogData = {
      user: user ?? null,
      companyId: (user?.company_id ?? this.filterForm.getRawValue().company_id?.trim()) || null,
      platformContext: true,
      companies: this.companies().map((c) => ({ id: c.id, name: c.name })),
      createAccountType,
    };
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
            this.closeDrawer();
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
