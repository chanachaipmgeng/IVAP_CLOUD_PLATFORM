import { Component, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { EnterpriseService } from '../../core/services/enterprise.service';
import { TenantRoleResponse } from '../../core/models';
import { IvapFormFieldDirective } from '../../shared/components/ivap-form-field/ivap-form-field.directive';

export interface RbacRoleDialogData {
  role: TenantRoleResponse | null;
  permissionsCatalog: string[];
}

@Component({
  selector: 'app-rbac-role-dialog',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    ReactiveFormsModule,
    MatDialogModule,
    MatFormFieldModule,
    MatInputModule,
    MatButtonModule,
    MatCheckboxModule,
    MatIconModule,
    TranslateModule,
    IvapFormFieldDirective,
  ],
  template: `
    <h2 mat-dialog-title style="color: var(--text-primary);">
      {{ editing() ? ('ENTERPRISE.RBAC_EDIT_ROLE' | translate) : ('ENTERPRISE.RBAC_ADD_ROLE' | translate) }}
    </h2>
    <mat-dialog-content class="!max-h-[70vh]">
      <form [formGroup]="form" class="flex flex-col gap-4 mt-2 min-w-[min(100%,420px)]">
        @if (!editing()) {
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
            <mat-label>{{ 'ENTERPRISE.RBAC_ROLE_CODE' | translate }}</mat-label>
            <input matInput formControlName="code" placeholder="analyst" />
            <mat-hint>{{ 'ENTERPRISE.RBAC_CODE_HINT' | translate }}</mat-hint>
          </mat-form-field>
        } @else {
          <p class="text-xs m-0 font-mono" style="color: var(--text-secondary);">
            {{ 'ENTERPRISE.RBAC_ROLE_CODE' | translate }}: {{ data.role!.code }}
          </p>
        }
        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
          <mat-label>{{ 'COMMON.NAME' | translate }}</mat-label>
          <input matInput formControlName="name" />
        </mat-form-field>
        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
          <mat-label>{{ 'ENTERPRISE.RBAC_DESCRIPTION' | translate }}</mat-label>
          <textarea matInput formControlName="description" rows="2"></textarea>
        </mat-form-field>
        <div>
          <p class="text-xs font-semibold uppercase tracking-wider m-0 mb-2" style="color: var(--text-secondary);">
            {{ 'ENTERPRISE.RBAC_PERMISSIONS' | translate }}
          </p>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-1 max-h-48 overflow-y-auto rounded-lg p-3 glass-inset-row">
            @for (perm of data.permissionsCatalog; track perm) {
              <mat-checkbox
                [checked]="selectedPermissions().includes(perm)"
                (change)="togglePermission(perm, $event.checked)"
                class="!text-xs"
              >
                <span class="font-mono text-xs">{{ perm }}</span>
              </mat-checkbox>
            }
          </div>
        </div>
      </form>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-stroked-button mat-dialog-close>{{ 'COMMON.CANCEL' | translate }}</button>
      <button
        mat-flat-button
        color="primary"
        (click)="save()"
        [disabled]="form.invalid || saving() || selectedPermissions().length === 0"
      >
        {{ saving() ? ('COMMON.LOADING' | translate) : ('COMMON.SAVE' | translate) }}
      </button>
    </mat-dialog-actions>
  `,
})
export class RbacRoleDialogComponent {
  private fb = inject(FormBuilder);
  private dialogRef = inject(MatDialogRef<RbacRoleDialogComponent>);
  private enterprise = inject(EnterpriseService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  readonly data = inject(MAT_DIALOG_DATA) as RbacRoleDialogData;

  saving = signal(false);
  selectedPermissions = signal<string[]>([]);
  editing = computed(() => this.data.role != null);

  form = this.fb.nonNullable.group({
    code: [
      this.data.role?.code ?? '',
      this.data.role ? [] : [Validators.required, Validators.pattern(/^[a-z][a-z0-9_]*$/)],
    ],
    name: [this.data.role?.name ?? '', Validators.required],
    description: [this.data.role?.description ?? ''],
  });

  constructor() {
    this.selectedPermissions.set([...(this.data.role?.permissions ?? [])]);
  }

  togglePermission(perm: string, checked: boolean): void {
    this.selectedPermissions.update((list) => {
      const set = new Set(list);
      if (checked) set.add(perm);
      else set.delete(perm);
      return [...set].sort();
    });
  }

  save(): void {
    if (this.form.invalid || this.selectedPermissions().length === 0) return;
    this.saving.set(true);
    const raw = this.form.getRawValue();
    const perms = this.selectedPermissions();

    if (this.data.role) {
      this.enterprise
        .updateTenantRole(this.data.role.id, {
          name: raw.name,
          description: raw.description || null,
          permissions: perms,
        })
        .subscribe({
          next: (row) => {
            this.toastr.success(this.translate.instant('ENTERPRISE.RBAC_ROLE_SAVED'));
            this.dialogRef.close(row);
          },
          error: (err) => {
            this.saving.set(false);
            this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'));
          },
        });
    } else {
      this.enterprise
        .createTenantRole({
          code: raw.code,
          name: raw.name,
          description: raw.description || null,
          permissions: perms,
        })
        .subscribe({
          next: (row) => {
            this.toastr.success(this.translate.instant('ENTERPRISE.RBAC_ROLE_CREATED'));
            this.dialogRef.close(row);
          },
          error: (err) => {
            this.saving.set(false);
            this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'));
          },
        });
    }
  }
}
