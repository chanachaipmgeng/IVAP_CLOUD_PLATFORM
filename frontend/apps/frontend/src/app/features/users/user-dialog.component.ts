import { Component, computed, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { forkJoin, of, switchMap } from 'rxjs';
import { catchError } from 'rxjs/operators';
import { UserService } from '@app/core/services/user.service';
import { EnterpriseService } from '@app/core/services/enterprise.service';
import { TokenService } from '@app/core/services/token.service';
import { UserDialogData, UserEmployeeProfile, UserResponse, TenantRoleResponse } from '@app/core/models';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { userAvatarUrl, userInitials } from '@app/core/utils/user-avatar-url';

@Component({
  selector: 'app-user-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatButtonToggleModule,
    MatIconModule,
    MatSlideToggleModule,
    MatProgressSpinnerModule,
    TranslateModule,
    IvapFormFieldDirective,
  ],
  templateUrl: './user-dialog.component.html',
})
export class UserDialogComponent implements OnInit {
  private fb = inject(FormBuilder);
  private dialogRef = inject(MatDialogRef<UserDialogComponent>);
  private userService = inject(UserService);
  private enterprise = inject(EnterpriseService);
  private tokenService = inject(TokenService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private destroyRef = inject(DestroyRef);
  private dialogData = inject(MAT_DIALOG_DATA) as UserDialogData | UserResponse | null;

  saving = signal(false);
  tenantRoles = signal<TenantRoleResponse[]>([]);
  avatarPreviewUrl = signal<string | null>(null);
  pendingAvatarFile = signal<File | null>(null);
  removeExistingAvatar = signal(false);

  private resolved = (): UserDialogData => {
    const raw = this.dialogData;
    if (raw && typeof raw === 'object' && 'user' in raw) {
      return raw as UserDialogData;
    }
    return { user: (raw as UserResponse | null) ?? null, companyId: null };
  };

  editingUser = computed(() => this.resolved().user);
  platformContext = computed(() => !!this.resolved().platformContext);
  companyOptions = computed(() => this.resolved().companies ?? []);
  accountKind = signal<'tenant' | 'platform'>(this.resolved().createAccountType ?? 'tenant');

  isPlatformAccount = computed(() => {
    const u = this.editingUser();
    if (u) {
      return !u.company_id && u.role === 'superadmin';
    }
    return this.accountKind() === 'platform';
  });

  showAccountTypePicker = computed(() => this.platformContext() && !this.editingUser());
  showCompanyPicker = computed(
    () => this.platformContext() && !this.editingUser() && this.accountKind() === 'tenant',
  );
  showRoleSelect = computed(() => !this.isPlatformAccount());

  existingAvatarUrl = computed(() => {
    if (this.removeExistingAvatar()) return null;
    return userAvatarUrl(this.editingUser());
  });

  initials = computed(() => userInitials(this.form.controls.full_name.value));

  form = this.fb.nonNullable.group({
    account_type: [(this.resolved().createAccountType ?? 'tenant') as 'tenant' | 'platform'],
    picker_company_id: [this.resolved().companyId?.trim() ?? ''],
    email: [this.resolved().user?.email ?? '', [Validators.required, Validators.email]],
    password: ['', this.resolved().user ? [] : [Validators.required, Validators.minLength(8)]],
    full_name: [this.resolved().user?.full_name ?? '', Validators.required],
    role_id: [''],
    is_active: [this.resolved().user?.is_active ?? true],
    employee_profile: this.fb.group({
      employee_id: [this.resolved().user?.employee_id ?? ''],
      phone: [this.resolved().user?.phone ?? ''],
      department: [this.resolved().user?.department ?? ''],
      job_title: [this.resolved().user?.job_title ?? ''],
      notes: [this.resolved().user?.notes ?? ''],
    }),
  });

  ngOnInit(): void {
    if (this.resolved().createAccountType) {
      this.form.patchValue({ account_type: this.resolved().createAccountType! });
      this.accountKind.set(this.resolved().createAccountType!);
    }
    this.syncAccountTypeValidators(this.accountKind());
    this.form.controls.account_type.valueChanges
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((kind) => {
        this.accountKind.set(kind);
        this.syncAccountTypeValidators(kind);
        if (kind === 'tenant') {
          this.loadTenantRoles();
        } else {
          this.tenantRoles.set([]);
        }
      });

    this.form.controls.picker_company_id.valueChanges
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.loadTenantRoles());

    if (!this.isPlatformAccount()) {
      this.loadTenantRoles();
    }
  }

  private syncAccountTypeValidators(kind: 'tenant' | 'platform'): void {
    const picker = this.form.controls.picker_company_id;
    const role = this.form.controls.role_id;
    if (kind === 'platform') {
      picker.clearValidators();
      role.clearValidators();
    } else if (this.showCompanyPicker()) {
      picker.setValidators([Validators.required]);
      role.setValidators([Validators.required]);
    } else {
      picker.clearValidators();
      role.setValidators([Validators.required]);
    }
    picker.updateValueAndValidity({ emitEvent: false });
    role.updateValueAndValidity({ emitEvent: false });
  }

  private effectiveCompanyId(): string | undefined {
    const u = this.editingUser();
    if (u?.company_id?.trim()) {
      return u.company_id.trim();
    }
    const picked = this.form.controls.picker_company_id.value.trim();
    if (picked) return picked;
    return (
      this.resolved().companyId?.trim() ||
      this.tokenService.getCompanyId()?.trim() ||
      undefined
    );
  }

  private loadTenantRoles(): void {
    if (this.isPlatformAccount()) {
      this.tenantRoles.set([]);
      return;
    }
    const companyId = this.effectiveCompanyId();
    if (!companyId) {
      this.tenantRoles.set([]);
      return;
    }
    const u = this.editingUser();
    const roles$ = this.enterprise.listTenantRoles(companyId);
    const assignment$ = u
      ? this.enterprise.getUserRoleAssignment(u.id, companyId).pipe(catchError(() => of(null)))
      : of(null);

    forkJoin({ roles: roles$, assignment: assignment$ }).subscribe({
      next: ({ roles, assignment }) => {
        this.tenantRoles.set(roles);
        const fallback = roles.find((r) => r.code === (u?.role ?? 'user'))?.id ?? roles[0]?.id ?? '';
        this.form.patchValue({ role_id: assignment?.role_id ?? fallback });
      },
    });
  }

  onAvatarSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    this.revokePreview();
    this.pendingAvatarFile.set(file);
    this.avatarPreviewUrl.set(URL.createObjectURL(file));
    this.removeExistingAvatar.set(false);
    input.value = '';
  }

  clearAvatarSelection(): void {
    this.revokePreview();
    this.pendingAvatarFile.set(null);
    if (this.editingUser()?.avatar_url) {
      this.removeExistingAvatar.set(true);
    }
  }

  private revokePreview(): void {
    const url = this.avatarPreviewUrl();
    if (url) URL.revokeObjectURL(url);
    this.avatarPreviewUrl.set(null);
  }

  private employeePayload(): UserEmployeeProfile {
    const ep = this.form.controls.employee_profile.getRawValue();
    return {
      employee_id: (ep.employee_id ?? '').trim() || null,
      phone: (ep.phone ?? '').trim() || null,
      department: (ep.department ?? '').trim() || null,
      job_title: (ep.job_title ?? '').trim() || null,
      notes: (ep.notes ?? '').trim() || null,
    };
  }

  private legacyRoleForCreate(roleId: string): 'company_admin' | 'user' {
    const role = this.tenantRoles().find((r) => r.id === roleId);
    if (role?.code === 'company_admin') return 'company_admin';
    return 'user';
  }

  private applyAvatar(userId: string) {
    const file = this.pendingAvatarFile();
    if (file) {
      return this.userService.uploadAvatar(userId, file);
    }
    if (this.removeExistingAvatar()) {
      return this.userService.deleteAvatar(userId);
    }
    return of(null);
  }

  saveDisabled(): boolean {
    if (this.form.invalid || this.saving()) return true;
    if (this.showRoleSelect() && !this.tenantRoles().length) return true;
    return false;
  }

  save(): void {
    if (this.saveDisabled()) return;
    this.saving.set(true);
    const raw = this.form.getRawValue();
    const employee_profile = this.employeePayload();
    const u = this.editingUser();

    if (u) {
      const companyId = this.effectiveCompanyId();
      const update$ = this.userService.update(u.id, {
        full_name: raw.full_name,
        is_active: raw.is_active,
        employee_profile,
      });
      const chain = this.isPlatformAccount()
        ? update$.pipe(switchMap(() => this.applyAvatar(u.id)))
        : update$.pipe(
            switchMap(() =>
              this.enterprise.assignUserRole(u.id, { role_id: raw.role_id }, companyId),
            ),
            switchMap(() => this.applyAvatar(u.id)),
          );

      chain.subscribe({
        next: () => {
          this.toastr.success(this.translate.instant('TOAST.USER_UPDATED'), this.translate.instant('TOAST.SUCCESS'));
          this.dialogRef.close(true);
        },
        error: (e) => {
          this.saving.set(false);
          this.toastr.error(e.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
        },
      });
      return;
    }

    if (this.isPlatformAccount()) {
      this.userService
        .create({
          email: raw.email,
          password: raw.password,
          full_name: raw.full_name,
          role: 'superadmin',
          employee_profile,
        })
        .pipe(switchMap((r) => this.applyAvatar(r.id)))
        .subscribe({
          next: () => {
            this.toastr.success(this.translate.instant('TOAST.USER_CREATED'), this.translate.instant('TOAST.SUCCESS'));
            this.dialogRef.close(true);
          },
          error: (e) => {
            this.saving.set(false);
            this.toastr.error(e.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
          },
        });
      return;
    }

    const companyId = this.effectiveCompanyId();
    this.userService
      .create({
        email: raw.email,
        password: raw.password,
        full_name: raw.full_name,
        role: this.legacyRoleForCreate(raw.role_id),
        company_id: companyId,
        employee_profile,
      })
      .pipe(
        switchMap((r) =>
          this.enterprise.assignUserRole(r.id, { role_id: raw.role_id }, companyId).pipe(
            switchMap(() => this.applyAvatar(r.id)),
          ),
        ),
      )
      .subscribe({
        next: () => {
          this.toastr.success(this.translate.instant('TOAST.USER_CREATED'), this.translate.instant('TOAST.SUCCESS'));
          this.dialogRef.close(true);
        },
        error: (e) => {
          this.saving.set(false);
          this.toastr.error(e.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
        },
      });
  }
}
