import { Component, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { UserService } from '../../core/services/user.service';
import { TokenService } from '../../core/services/token.service';
import { UserDialogData, UserResponse } from '../../core/models';

@Component({
  selector: 'app-user-dialog',
  standalone: true,
  imports: [ReactiveFormsModule, MatDialogModule, MatFormFieldModule, MatInputModule, MatSelectModule, MatButtonModule, MatIconModule, TranslateModule],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">{{ editingUser() ? ('COMMON.EDIT' | translate) : ('COMMON.ADD' | translate) }} {{ 'USERS.TITLE' | translate }}</h2>
    <mat-dialog-content>
      <form [formGroup]="form" class="flex flex-col gap-4 mt-2">
        @if (!editingUser()) {
          <label class="block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">Email</label>
          <mat-form-field appearance="outline"><input matInput formControlName="email" type="email"></mat-form-field>
          <label class="block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">Password</label>
          <mat-form-field appearance="outline"><input matInput formControlName="password" type="password"></mat-form-field>
        }
        <label class="block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">Full Name</label>
        <mat-form-field appearance="outline"><input matInput formControlName="full_name"></mat-form-field>
        <label class="block text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary);">Role</label>
        <mat-form-field appearance="outline">
          <mat-select formControlName="role">
            <mat-option value="company_admin">Company Admin</mat-option>
            <mat-option value="user">User</mat-option>
          </mat-select>
        </mat-form-field>
      </form>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button mat-dialog-close style="color: var(--text-muted);">{{ 'COMMON.CANCEL' | translate }}</button>
      <button mat-flat-button (click)="save()" [disabled]="form.invalid || saving()" class="!rounded-xl"
              style="background: linear-gradient(135deg, var(--accent-cyan), var(--accent-blue)) !important; color: white !important;">
        {{ saving() ? ('COMMON.LOADING' | translate) : ('COMMON.SAVE' | translate) }}
      </button>
    </mat-dialog-actions>
  `,
})
export class UserDialogComponent {
  private fb = inject(FormBuilder);
  private dialogRef = inject(MatDialogRef<UserDialogComponent>);
  private userService = inject(UserService);
  private tokenService = inject(TokenService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private dialogData = inject(MAT_DIALOG_DATA) as UserDialogData | UserResponse | null;
  saving = signal(false);

  /** Supports legacy ``MAT_DIALOG_DATA`` = ``UserResponse | null`` only. */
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
    role: [this.resolved().user?.role ?? 'user', Validators.required],
  });

  save(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const raw = this.form.getRawValue();

    const u = this.editingUser();
    if (u) {
      this.userService.update(u.id, { full_name: raw.full_name, role: raw.role as 'company_admin' | 'user' }).subscribe({
        next: (r) => { this.toastr.success(this.translate.instant('TOAST.USER_UPDATED'), this.translate.instant('TOAST.SUCCESS')); this.dialogRef.close(r); },
        error: (e) => { this.saving.set(false); this.toastr.error(e.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR')); },
      });
    } else {
      const companyId =
        this.resolved().companyId?.trim() ||
        this.tokenService.getCompanyId() ||
        undefined;
      this.userService.create({ email: raw.email, password: raw.password, full_name: raw.full_name, role: raw.role as 'company_admin' | 'user', company_id: companyId }).subscribe({
        next: (r) => { this.toastr.success(this.translate.instant('TOAST.USER_CREATED'), this.translate.instant('TOAST.SUCCESS')); this.dialogRef.close(r); },
        error: (e) => { this.saving.set(false); this.toastr.error(e.error?.detail || this.translate.instant('TOAST.ERROR'), this.translate.instant('TOAST.ERROR')); },
      });
    }
  }
}
