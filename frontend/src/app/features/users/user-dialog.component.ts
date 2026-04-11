import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { ToastrService } from 'ngx-toastr';
import { AuthService } from '../../core/services/auth.service';
import { UserService } from '../../core/services/user.service';
import { TokenService } from '../../core/services/token.service';
import { UserResponse } from '../../core/models';

@Component({
  selector: 'app-user-dialog',
  standalone: true,
  imports: [ReactiveFormsModule, MatDialogModule, MatFormFieldModule, MatInputModule, MatSelectModule, MatButtonModule, MatIconModule],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">{{ data ? 'Edit User' : 'Add User' }}</h2>
    <mat-dialog-content>
      <form [formGroup]="form" class="flex flex-col gap-4 mt-2">
        @if (!data) {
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
      <button mat-button mat-dialog-close style="color: var(--text-muted);">Cancel</button>
      <button mat-flat-button (click)="save()" [disabled]="form.invalid || saving()" class="!rounded-xl"
              style="background: linear-gradient(135deg, var(--accent-cyan), var(--accent-blue)) !important; color: white !important;">
        {{ saving() ? 'Saving...' : 'Save' }}
      </button>
    </mat-dialog-actions>
  `,
})
export class UserDialogComponent {
  private fb = inject(FormBuilder);
  private dialogRef = inject(MatDialogRef<UserDialogComponent>);
  private authService = inject(AuthService);
  private userService = inject(UserService);
  private tokenService = inject(TokenService);
  private toastr = inject(ToastrService);
  data: UserResponse | null = inject(MAT_DIALOG_DATA);
  saving = signal(false);

  form = this.fb.nonNullable.group({
    email: [this.data?.email ?? '', [Validators.required, Validators.email]],
    password: ['', this.data ? [] : [Validators.required, Validators.minLength(8)]],
    full_name: [this.data?.full_name ?? '', Validators.required],
    role: [this.data?.role ?? 'user', Validators.required],
  });

  save(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const raw = this.form.getRawValue();

    if (this.data) {
      this.userService.update(this.data.id, { full_name: raw.full_name, role: raw.role as 'company_admin' | 'user' }).subscribe({
        next: (r) => { this.toastr.success('User updated', 'Success'); this.dialogRef.close(r); },
        error: (e) => { this.saving.set(false); this.toastr.error(e.error?.detail || 'Failed', 'Error'); },
      });
    } else {
      const companyId = this.tokenService.getCompanyId() ?? undefined;
      this.authService.register({ email: raw.email, password: raw.password, full_name: raw.full_name, role: raw.role as 'company_admin' | 'user', company_id: companyId }).subscribe({
        next: (r) => { this.toastr.success('User created', 'Success'); this.dialogRef.close(r); },
        error: (e) => { this.saving.set(false); this.toastr.error(e.error?.detail || 'Failed', 'Error'); },
      });
    }
  }
}
