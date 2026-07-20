import { Component, computed, DestroyRef, inject, OnInit, signal } from '@angular/core';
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
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { debounceTime, distinctUntilChanged } from 'rxjs/operators';
import { PageEvent } from '@angular/material/paginator';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { UserService } from '@app/core/services/user.service';
import { ExportService } from '@app/core/services/export.service';
import { UserResponse } from '@app/core/models';
import { TokenService } from '@app/core/services/token.service';
import {
  ConfirmDialogComponent,
  ConfirmDialogData,
} from '@app/shared/components/confirm-dialog/confirm-dialog.component';
import { SkeletonLoaderComponent } from '@app/shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '@app/shared/components/empty-state/empty-state.component';
import { IvapPaginatorComponent } from '@app/shared/components/ivap-paginator/ivap-paginator.component';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { IVAP_FIELD_WIDTH_FULL } from '@app/shared/components/ivap-form-field/ivap-form-field.constants';
import { PageHeaderComponent } from '@app/shared/components/page-header/page-header.component';
import { KpiGridComponent } from '@app/shared/components/kpi-grid/kpi-grid.component';
import { StatisticsCardComponent } from '@app/shared/components/statistics-card/statistics-card.component';
import { ViewToggleComponent } from '@app/shared/components/view-toggle/view-toggle.component';
import type { ViewToggleOption } from '@app/shared/components/view-toggle/view-toggle.model';
import { UserDetailDrawerComponent } from '@app/shared/components/user-detail-drawer/user-detail-drawer.component';
import { userAvatarUrl, userInitials } from '@app/core/utils/user-avatar-url';

type UserStatusFilter = 'all' | 'active' | 'inactive' | 'face_enrolled';
type UserViewMode = 'grid' | 'table';

@Component({
  selector: 'app-user-management',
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
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    ReactiveFormsModule,
    TranslateModule,
    SkeletonLoaderComponent,
    EmptyStateComponent,
    IvapPaginatorComponent,
    IvapFormFieldDirective,
    PageHeaderComponent,
    KpiGridComponent,
    StatisticsCardComponent,
    ViewToggleComponent,
    UserDetailDrawerComponent,
  ],
  templateUrl: './user-management.component.html',
})
export class UserManagementComponent implements OnInit {
  readonly fieldWidthFull = IVAP_FIELD_WIDTH_FULL;
  readonly viewOptions: ViewToggleOption[] = [
    { value: 'grid', icon: 'grid_view', labelKey: 'USERS.VIEW_GRID' },
    { value: 'table', icon: 'table_rows', labelKey: 'USERS.VIEW_TABLE' },
  ];

  private userService = inject(UserService);
  private tokenService = inject(TokenService);
  private exportService = inject(ExportService);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private router = inject(Router);
  private route = inject(ActivatedRoute);
  private destroyRef = inject(DestroyRef);

  companyContextId = signal<string | undefined>(undefined);
  searchControl = new FormControl('', { nonNullable: true });
  statusFilter = new FormControl<UserStatusFilter>('all', { nonNullable: true });

  users = signal<UserResponse[]>([]);
  loading = signal(false);
  loadError = signal(false);
  total = signal(0);
  pageSize = 20;
  currentSkip = 0;
  pageIndex = signal(0);
  viewMode = signal<UserViewMode>(
    (localStorage.getItem('users_view_mode') as UserViewMode) === 'table' ? 'table' : 'grid',
  );
  drawerOpen = signal(false);
  selectedUser = signal<UserResponse | null>(null);
  rowMenuUser = signal<UserResponse | null>(null);

  readonly roleLabelBound = (u: UserResponse): string => this.roleLabel(u);
  readonly roleChipStyleBound = (u: UserResponse): { background: string; color: string; border: string } =>
    this.roleChipStyle(u);

  displayedColumns = ['avatar', 'full_name', 'email', 'role', 'face_status', 'is_active', 'actions'];

  readonly filteredUsers = computed(() => {
    const filter = this.statusFilter.value;
    const rows = this.users();
    if (filter === 'active') return rows.filter((u) => u.is_active);
    if (filter === 'inactive') return rows.filter((u) => !u.is_active);
    if (filter === 'face_enrolled') return rows.filter((u) => u.has_face_enrolled);
    return rows;
  });

  readonly statActive = computed(() => this.users().filter((u) => u.is_active).length);
  readonly statInactive = computed(() => this.users().filter((u) => !u.is_active).length);
  readonly statFace = computed(() => this.users().filter((u) => u.has_face_enrolled).length);

  ngOnInit(): void {
    this.route.queryParamMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((pm) => {
      const q = pm.get('company_id')?.trim();
      const role = this.tokenService.getRole();
      const fromToken = this.tokenService.getCompanyId()?.trim() || undefined;
      const id = role === 'superadmin' ? q || undefined : (fromToken ?? (q || undefined));
      this.companyContextId.set(id);
      this.currentSkip = 0;
      this.pageIndex.set(0);
      this.loadUsers(0);
    });

    this.searchControl.valueChanges
      .pipe(debounceTime(400), distinctUntilChanged(), takeUntilDestroyed(this.destroyRef))
      .subscribe(() => {
        this.currentSkip = 0;
        this.pageIndex.set(0);
        this.loadUsers(0);
      });

    this.statusFilter.valueChanges.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(() => {
      this.closeDrawer();
    });
  }

  loadUsers(skip: number = this.currentSkip): void {
    this.currentSkip = skip;
    this.pageIndex.set(this.pageSize ? Math.floor(skip / this.pageSize) : 0);
    const companyId = this.companyContextId();
    if (!companyId) {
      this.users.set([]);
      this.total.set(0);
      this.loading.set(false);
      return;
    }

    const term = this.searchControl.value.trim() || undefined;
    this.loading.set(true);
    this.loadError.set(false);

    this.userService
      .list({
        company_id: companyId,
        skip: this.currentSkip,
        limit: this.pageSize,
        q: term,
      })
      .subscribe({
        next: (data) => {
          this.users.set(data.items);
          this.total.set(data.total);
          this.loading.set(false);
          const sel = this.selectedUser();
          if (sel) {
            const updated = data.items.find((u) => u.id === sel.id);
            if (updated) this.selectedUser.set(updated);
          }
        },
        error: (err) => {
          this.loading.set(false);
          this.loadError.set(true);
          this.toastr.error(
            err.error?.detail || this.translate.instant('TOAST.ERROR'),
            this.translate.instant('TOAST.ERROR'),
          );
        },
      });
  }

  onPage(event: PageEvent): void {
    this.pageSize = event.pageSize;
    this.loadUsers(event.pageIndex * event.pageSize);
  }

  onViewModeChange(value: string): void {
    const mode: UserViewMode = value === 'table' ? 'table' : 'grid';
    this.viewMode.set(mode);
    localStorage.setItem('users_view_mode', mode);
  }

  openDetail(user: UserResponse): void {
    this.selectedUser.set(user);
    this.drawerOpen.set(true);
  }

  closeDrawer(): void {
    this.drawerOpen.set(false);
  }

  openRowMenu(user: UserResponse, event: Event): void {
    event.stopPropagation();
    this.rowMenuUser.set(user);
  }

  avatarUrl(user: UserResponse): string | null {
    return userAvatarUrl(user);
  }

  initials(name: string): string {
    return userInitials(name);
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
            this.loadUsers();
          },
          error: (err) =>
            this.toastr.error(
              err.error?.detail || this.translate.instant('TOAST.USER_DEACTIVATE_FAIL'),
              this.translate.instant('TOAST.ERROR'),
            ),
        });
      });
  }

  async openDialog(user?: UserResponse): Promise<void> {
    const { UserDialogComponent } = await import('../user-dialog.component');
    this.dialog
      .open(UserDialogComponent, {
        ...APP_M3_DIALOG_DEFAULTS,
        data: { user: user ?? null, companyId: this.companyContextId() ?? null },
      })
      .afterClosed()
      .subscribe((result) => {
        if (result) {
          this.loadUsers();
          if (user && this.selectedUser()?.id === user.id) {
            this.userService.getById(user.id).subscribe({
              next: (fresh) => this.selectedUser.set(fresh),
            });
          }
        }
      });
  }

  async openFaceEnroll(user: UserResponse): Promise<void> {
    const { FaceEnrollDialogComponent } = await import('../face-enroll-dialog.component');
    this.dialog
      .open(FaceEnrollDialogComponent, { ...APP_M3_DIALOG_DEFAULTS, data: user })
      .afterClosed()
      .subscribe((result) => {
        if (result) this.loadUsers();
      });
  }

  openFaceFullPage(user: UserResponse): void {
    const q = this.facePageQueryParams(user);
    void this.router.navigate(['/app', 'users', user.id, 'face'], { queryParams: q });
  }

  private facePageQueryParams(user: UserResponse): Record<string, string> {
    if (this.tokenService.getRole() !== 'superadmin') {
      return {};
    }
    const cid = user.company_id?.trim() || this.companyContextId()?.trim();
    return cid ? { company_id: cid } : {};
  }

  clearFaceEmbedding(user: UserResponse): void {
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
            this.loadUsers();
          },
          error: (err) =>
            this.toastr.error(
              err.error?.detail || this.translate.instant('TOAST.FACE_CLEAR_FAIL'),
              this.translate.instant('TOAST.ERROR'),
            ),
        });
      });
  }

  exportExcel(): void {
    const active = this.translate.instant('COMMON.ACTIVE');
    const inactive = this.translate.instant('COMMON.INACTIVE');
    const data = this.filteredUsers().map((u) => ({
      [this.translate.instant('COMMON.NAME')]: u.full_name,
      [this.translate.instant('USERS.EMAIL')]: u.email,
      [this.translate.instant('USERS.ROLE')]: this.roleLabel(u),
      [this.translate.instant('USERS.EMPLOYEE_ID')]: u.employee_id ?? '',
      [this.translate.instant('USERS.DEPARTMENT')]: u.department ?? '',
      [this.translate.instant('COMMON.STATUS')]: u.is_active ? active : inactive,
    }));
    this.exportService.exportToExcel(data, 'users', this.translate.instant('USERS.EXPORT_TITLE'));
  }

  exportPDF(): void {
    const active = this.translate.instant('COMMON.ACTIVE');
    const inactive = this.translate.instant('COMMON.INACTIVE');
    const columns = [
      this.translate.instant('COMMON.NAME'),
      this.translate.instant('USERS.EMAIL'),
      this.translate.instant('USERS.ROLE'),
      this.translate.instant('COMMON.STATUS'),
    ];
    const rows = this.filteredUsers().map((u) => [
      u.full_name,
      u.email,
      this.roleLabel(u),
      u.is_active ? active : inactive,
    ]);
    this.exportService.exportToPDF(columns, rows, 'users', this.translate.instant('USERS.EXPORT_TITLE'));
  }

  superadminManagingCompany(): boolean {
    return this.tokenService.getRole() === 'superadmin' && !!this.companyContextId();
  }

  roleLabel(user: UserResponse): string {
    return user.assigned_role_name?.trim() || user.assigned_role_code?.trim() || user.role;
  }

  roleCode(user: UserResponse): string {
    return user.assigned_role_code?.trim() || user.role;
  }

  roleChipStyle(user: UserResponse): { background: string; color: string; border: string } {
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
