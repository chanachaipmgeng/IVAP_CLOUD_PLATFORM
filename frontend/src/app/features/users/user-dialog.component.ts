import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { forkJoin, of } from 'rxjs';
import { catchError } from 'rxjs/operators';
import { UserService } from '../../core/services/user.service';
import { EnterpriseService } from '../../core/services/enterprise.service';
import { TokenService } from '../../core/services/token.service';
import { UserDialogData, UserResponse, TenantRoleResponse } from '../../core/models';
import { IvapFormFieldDirective } from '../../shared/components/ivap-form-field/ivap-form-field.directive';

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
    MatIconModule,
    TranslateModule,
    IvapFormFieldDirective,
  ],
  template: `
    <h2 mat-dialog-title>{{ editingUser() ? ('COMMON.EDIT' | translate) : ('COMMON.ADD' | translate) }} {{ 'USERS.TITLE' | translate }}</h2>
    <mat-dialog-content>
      <form [formGroup]="form" class="flex flex-col gap-1 mt-2">
        @if (!editingUser()) {
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic">
            <mat-label>{{ 'USERS.EMAIL' | translate }}</mat-label>
            <input matInput formControlName="email" type="email" />
          </mat-form-field>
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic">
            <mat-label>{{ 'AUTH.PASSWORD_LABEL' | translate }}</mat-label>
            <input matInput formControlName="password" type="password" />
          </mat-form-field>
        }
        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic">
          <mat-label>{{ 'USERS.FULL_NAME' | translate }}</mat-label>
          <input matInput formControlName="full_name" />
        </mat-form-field>
        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic">
          <mat-label>{{ 'ENTERPRISE.RBAC_ASSIGN_ROLE' | translate }}</mat-label>
          <mat-select formControlName="role_id">
            @for (r of tenantRoles(); track r.id) {
              <mat-option [value]="r.id">{{ r.name }} ({{ r.code }})</mat-option>
            }
          </mat-select>
        </mat-form-field>
      </form>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button mat-dialog-close>{{ 'COMMON.CANCEL' | translate }}</button>
      <button mat-flat-button color="primary" (click)="save()" [disabled]="form.invalid || saving() || !tenantRoles().length">
        {{ saving() ? ('COMMON.LOADING' | translate) : ('COMMON.SAVE' | translate) }}
      </button>
    </mat-dialog-actions>
  `,
})
export class UserDialogComponent implements OnInit {
  private fb = inject(FormBuilder);
  private dialogRef = inject(MatDialogRef<UserDialogComponent>);
  private userService = inject(UserService);
  private enterprise = inject(EnterpriseService);
  private tokenService = inject(TokenService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private dialogData = inject(MAT_DIALOG_DATA) as UserDialogData | UserResponse | null;
  saving = signal(false);
  tenantRoles = signal<TenantRoleResponse[]>([]);

  private resolved = (): UserDialogData => {
    const raw = this.dialogData;
    if (raw && typeof raw === 'object' && 'user' in raw) {
      return raw as UserDialogData;
    }
    return { user: (raw as UserResponse | null) ?? null, companyId: null };
  };

  editingUser = computed(() => this.resolved().user);

  form = this.fb.nonNullable.group({
    email: [this.resolved().user?.email ?? '', [Validators.required, Validators.email]],
    password: ['', this.resolved().user ? [] : [Validators.required, Validators.minLength(8)]],
    full_name: [this.resolved().user?.full_name ?? '', Validators.required],
    role_id: ['', Validators.required],
  });

  ngOnInit(): void {
    const u = this.editingUser();
    const companyId = this.resolved().companyId?.trim() || this.tokenService.getCompanyId() || undefined;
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

  private legacyRoleForCreate(roleId: string): 'company_admin' | 'user' {
    const role = this.tenantRoles().find((r) => r.id === roleId);
    if (role?.code === 'company_admin') return 'company_admin';
    return 'user';
  }

  save(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const raw = this.form.getRawValue();
    const roleId = raw.role_id;
    const companyId =
      this.resolved().companyId?.trim() ||
      this.tokenService.getCompanyId() ||
      undefined;

    const u = this.editingUser();
    if (u) {
      this.userService.update(u.id, { full_name: raw.full_name }).subscribe({
        next: (r) => {
          this.enterprise.assignUserRole(u.id, { role_id: roleId }, companyId).subscribe({
            next: () => {
              this.toastr.success(this.translate.instant('TOAST.USER_UPDATED'), this.translate.instant('TOAST.SUCCESS'));
              this.dialogRef.close(r);
            },
            error: (e) => {
              this.saving.set(false);
              this.toastr.error(e.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
            },
          });
        },
        error: (e) => {
          this.saving.set(false);
          this.toastr.error(e.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
        },
      });
    } else {
      this.userService
        .create({
          email: raw.email,
          password: raw.password,
          full_name: raw.full_name,
          role: this.legacyRoleForCreate(roleId),
          company_id: companyId,
        })
        .subscribe({
          next: (r) => {
            this.enterprise.assignUserRole(r.id, { role_id: roleId }, companyId).subscribe({
              next: () => {
                this.toastr.success(this.translate.instant('TOAST.USER_CREATED'), this.translate.instant('TOAST.SUCCESS'));
                this.dialogRef.close(r);
              },
              error: (e) => {
                this.saving.set(false);
                this.toastr.error(e.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
              },
            });
          },
          error: (e) => {
            this.saving.set(false);
            this.toastr.error(e.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR'));
          },
        });
    }
  }
}
