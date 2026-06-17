import { Component, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatTableModule } from '@angular/material/table';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatDialog } from '@angular/material/dialog';
import { MatChipsModule } from '@angular/material/chips';
import { DatePipe } from '@angular/common';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { ToastrService } from 'ngx-toastr';
import { forkJoin } from 'rxjs';
import { EnterpriseService } from '../../core/services/enterprise.service';
import { DataExportJobResponse, RbacMeResponse, SsoProviderResponse, TenantRoleResponse } from '../../core/models';
import { resolveApiMediaUrl } from '../../core/utils/api-media-url';
import { EmptyStateComponent } from '../../shared/components/empty-state/empty-state.component';
import { APP_M3_DIALOG_DEFAULTS } from '../../core/dialog/app-dialog-defaults';
import { ConfirmDialogComponent } from '../../shared/components/confirm-dialog/confirm-dialog.component';
import { IvapFormFieldDirective } from '../../shared/components/ivap-form-field/ivap-form-field.directive';
// RbacRoleDialogComponent dynamically imported in openRoleDialog().

@Component({
  selector: 'app-enterprise-admin-panel',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
  imports: [
    ReactiveFormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatSlideToggleModule,
    MatTableModule,
    MatProgressBarModule,
    MatIconModule,
    DatePipe,
    TranslateModule,
    EmptyStateComponent,
    IvapFormFieldDirective,
  ],
  template: `
    <div class="space-y-8">
      <section class="space-y-4">
        <div>
          <h2 class="text-sm font-semibold uppercase tracking-wider m-0" style="color: var(--text-secondary);">
            {{ 'ENTERPRISE.RBAC_TITLE' | translate }}
          </h2>
          <p class="text-xs mt-1 mb-0" style="color: var(--text-muted);">
            {{ 'ENTERPRISE.RBAC_HINT' | translate }}
          </p>
        </div>
        <div class="flex flex-wrap gap-2">
          <button mat-stroked-button type="button" (click)="openRoleDialog()">
            <mat-icon>add</mat-icon>
            {{ 'ENTERPRISE.RBAC_ADD_ROLE' | translate }}
          </button>
        </div>
        @if (rbacMe()) {
          <div class="rounded-xl glass-inset-row p-4 space-y-2">
            <p class="text-xs m-0" style="color: var(--text-secondary);">
              {{ 'ENTERPRISE.RBAC_MY_ROLES' | translate }}:
              <span class="font-mono">{{ rbacMe()!.roles.join(', ') || '—' }}</span>
            </p>
            <p class="text-xs m-0" style="color: var(--text-muted);">
              {{ 'ENTERPRISE.RBAC_MY_PERMISSIONS' | translate }}:
              <span class="font-mono break-all">{{ rbacMe()!.permissions.join(', ') || '—' }}</span>
            </p>
          </div>
        }
        @if (tenantRoles().length) {
          <div class="rounded-xl ivap-panel overflow-x-auto">
            <table mat-table [dataSource]="tenantRoles()" class="w-full min-w-[520px]">
              <ng-container matColumnDef="code">
                <th mat-header-cell *matHeaderCellDef>{{ 'ENTERPRISE.RBAC_ROLE_CODE' | translate }}</th>
                <td mat-cell *matCellDef="let row" class="text-xs font-mono">{{ row.code }}</td>
              </ng-container>
              <ng-container matColumnDef="name">
                <th mat-header-cell *matHeaderCellDef>{{ 'COMMON.NAME' | translate }}</th>
                <td mat-cell *matCellDef="let row">{{ row.name }}</td>
              </ng-container>
              <ng-container matColumnDef="permissions">
                <th mat-header-cell *matHeaderCellDef>{{ 'ENTERPRISE.RBAC_PERMISSIONS' | translate }}</th>
                <td mat-cell *matCellDef="let row" class="text-xs font-mono">{{ row.permissions.join(', ') }}</td>
              </ng-container>
              <ng-container matColumnDef="type">
                <th mat-header-cell *matHeaderCellDef>{{ 'ENTERPRISE.RBAC_TYPE' | translate }}</th>
                <td mat-cell *matCellDef="let row" class="text-xs">
                  @if (row.is_system) {
                    <span style="color: var(--text-muted);">{{ 'ENTERPRISE.RBAC_SYSTEM' | translate }}</span>
                  } @else {
                    <span style="color: var(--accent-cyan);">{{ 'ENTERPRISE.RBAC_CUSTOM' | translate }}</span>
                  }
                </td>
              </ng-container>
              <ng-container matColumnDef="actions">
                <th mat-header-cell *matHeaderCellDef class="w-24"></th>
                <td mat-cell *matCellDef="let row" class="text-right whitespace-nowrap">
                  @if (!row.is_system) {
                    <button mat-icon-button type="button" (click)="openRoleDialog(row)" [attr.aria-label]="'COMMON.EDIT' | translate">
                      <mat-icon>edit</mat-icon>
                    </button>
                    <button mat-icon-button type="button" (click)="confirmDeleteRole(row)" [attr.aria-label]="'COMMON.DELETE' | translate">
                      <mat-icon>delete</mat-icon>
                    </button>
                  }
                </td>
              </ng-container>
              <tr mat-header-row *matHeaderRowDef="rbacColumns"></tr>
              <tr mat-row *matRowDef="let row; columns: rbacColumns"></tr>
            </table>
          </div>
        }
      </section>

      <section class="space-y-4">
        <div>
          <h2 class="text-sm font-semibold uppercase tracking-wider m-0" style="color: var(--text-secondary);">
            {{ 'ENTERPRISE.EXPORT_JOBS_TITLE' | translate }}
          </h2>
          <p class="text-xs mt-1 mb-0" style="color: var(--text-muted);">
            {{ 'ENTERPRISE.EXPORT_JOBS_HINT' | translate }}
          </p>
        </div>
        <form [formGroup]="exportForm" (ngSubmit)="requestExport()" class="flex flex-wrap gap-3 items-end max-w-xl ivap-filter-toolbar">
          <mat-form-field ivapField="toolbar" appearance="outline" subscriptSizing="dynamic" class="flex-1 min-w-[160px]">
            <mat-label>{{ 'ENTERPRISE.EXPORT_TYPE' | translate }}</mat-label>
            <mat-select formControlName="export_type">
              <mat-option value="events">{{ 'ENTERPRISE.EXPORT_TYPE_EVENTS' | translate }}</mat-option>
              <mat-option value="users">{{ 'ENTERPRISE.EXPORT_TYPE_USERS' | translate }}</mat-option>
              <mat-option value="gdpr_full">{{ 'ENTERPRISE.EXPORT_TYPE_GDPR' | translate }}</mat-option>
            </mat-select>
          </mat-form-field>
          <button mat-flat-button color="primary" type="submit" [disabled]="exportForm.invalid || exportSubmitting()">
            {{ 'ENTERPRISE.REQUEST_EXPORT' | translate }}
          </button>
        </form>
        @if (exportLoading()) {
          <mat-progress-bar mode="indeterminate" />
        }
        @if (exportJobs().length) {
          <div class="rounded-xl ivap-panel overflow-x-auto">
            <table mat-table [dataSource]="exportJobs()" class="w-full min-w-[520px]">
              <ng-container matColumnDef="export_type">
                <th mat-header-cell *matHeaderCellDef>{{ 'ENTERPRISE.EXPORT_TYPE' | translate }}</th>
                <td mat-cell *matCellDef="let row" class="text-xs">{{ row.export_type }}</td>
              </ng-container>
              <ng-container matColumnDef="status">
                <th mat-header-cell *matHeaderCellDef>{{ 'COMMON.STATUS' | translate }}</th>
                <td mat-cell *matCellDef="let row" class="text-xs font-mono">{{ row.status }}</td>
              </ng-container>
              <ng-container matColumnDef="created_at">
                <th mat-header-cell *matHeaderCellDef>{{ 'EVENTS.TIME' | translate }}</th>
                <td mat-cell *matCellDef="let row" class="text-xs whitespace-nowrap">{{ row.created_at | date:'medium' }}</td>
              </ng-container>
              <ng-container matColumnDef="download">
                <th mat-header-cell *matHeaderCellDef>{{ 'ENTERPRISE.EXPORT_DOWNLOAD' | translate }}</th>
                <td mat-cell *matCellDef="let row" class="text-xs">
                  @if (row.status === 'completed' && row.file_path) {
                    <a
                      [href]="exportDownloadUrl(row.file_path)"
                      target="_blank"
                      rel="noopener noreferrer"
                      class="inline-flex items-center gap-1 auth-link"
                    >
                      <mat-icon style="font-size: 16px; width: 16px; height: 16px;">download</mat-icon>
                      {{ 'ENTERPRISE.EXPORT_DOWNLOAD' | translate }}
                    </a>
                  } @else if (row.status === 'failed') {
                    <span class="text-xs" style="color: var(--accent-red);" [title]="row.error_message || ''">{{ 'ENTERPRISE.EXPORT_FAILED' | translate }}</span>
                  } @else {
                    <span style="color: var(--text-muted);">—</span>
                  }
                </td>
              </ng-container>
              <tr mat-header-row *matHeaderRowDef="exportColumns"></tr>
              <tr mat-row *matRowDef="let row; columns: exportColumns"></tr>
            </table>
          </div>
        } @else if (!exportLoading()) {
          <app-empty-state icon="archive" [title]="'ENTERPRISE.NO_EXPORT_JOBS' | translate" />
        }
      </section>

      <section class="space-y-4">
        <div>
          <h2 class="text-sm font-semibold uppercase tracking-wider m-0" style="color: var(--text-secondary);">
            {{ 'ENTERPRISE.SSO_TITLE' | translate }}
          </h2>
          <p class="text-xs mt-1 mb-0" style="color: var(--text-muted);">
            {{ 'ENTERPRISE.SSO_HINT' | translate }}
          </p>
        </div>
        <form [formGroup]="ssoForm" (ngSubmit)="addSsoProvider()" class="grid grid-cols-1 sm:grid-cols-2 gap-3 max-w-2xl">
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic">
            <mat-label>{{ 'ENTERPRISE.SSO_NAME' | translate }}</mat-label>
            <input matInput formControlName="name" />
          </mat-form-field>
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic">
            <mat-label>{{ 'ENTERPRISE.SSO_TYPE' | translate }}</mat-label>
            <mat-select formControlName="provider_type">
              <mat-option value="oidc">OIDC</mat-option>
              <mat-option value="saml">SAML</mat-option>
            </mat-select>
          </mat-form-field>
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="sm:col-span-2">
            <mat-label>{{ 'ENTERPRISE.SSO_ISSUER' | translate }}</mat-label>
            <input matInput formControlName="issuer_url" placeholder="https://idp.example.com" />
          </mat-form-field>
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic">
            <mat-label>{{ 'ENTERPRISE.SSO_CLIENT_ID' | translate }}</mat-label>
            <input matInput formControlName="client_id" />
          </mat-form-field>
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic">
            <mat-label>{{ 'ENTERPRISE.SSO_CLIENT_SECRET' | translate }}</mat-label>
            <input matInput type="password" formControlName="client_secret" />
          </mat-form-field>
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="sm:col-span-2">
            <mat-label>{{ 'ENTERPRISE.SSO_EMAIL_DOMAINS' | translate }}</mat-label>
            <input matInput formControlName="email_domains" placeholder="example.com, corp.example.com" />
            <mat-hint>{{ 'ENTERPRISE.SSO_EMAIL_DOMAINS_HINT' | translate }}</mat-hint>
          </mat-form-field>
          <div class="sm:col-span-2 flex flex-wrap items-center gap-3">
            <mat-slide-toggle formControlName="is_active">{{ 'ENTERPRISE.SSO_ACTIVE' | translate }}</mat-slide-toggle>
            <button mat-stroked-button type="submit" [disabled]="ssoForm.invalid || ssoSubmitting()">
              {{ 'ENTERPRISE.SSO_ADD' | translate }}
            </button>
          </div>
        </form>
        @if (ssoProviders().length) {
          <div class="rounded-xl ivap-panel overflow-x-auto">
            <table mat-table [dataSource]="ssoProviders()" class="w-full min-w-[480px]">
              <ng-container matColumnDef="name">
                <th mat-header-cell *matHeaderCellDef>{{ 'COMMON.NAME' | translate }}</th>
                <td mat-cell *matCellDef="let row">{{ row.name }}</td>
              </ng-container>
              <ng-container matColumnDef="provider_type">
                <th mat-header-cell *matHeaderCellDef>{{ 'ENTERPRISE.SSO_TYPE' | translate }}</th>
                <td mat-cell *matCellDef="let row" class="text-xs uppercase">{{ row.provider_type }}</td>
              </ng-container>
              <ng-container matColumnDef="is_active">
                <th mat-header-cell *matHeaderCellDef>{{ 'COMMON.STATUS' | translate }}</th>
                <td mat-cell *matCellDef="let row" class="text-xs">{{ row.is_active ? ('COMMON.ACTIVE' | translate) : ('COMMON.INACTIVE' | translate) }}</td>
              </ng-container>
              <tr mat-header-row *matHeaderRowDef="ssoColumns"></tr>
              <tr mat-row *matRowDef="let row; columns: ssoColumns"></tr>
            </table>
          </div>
        }
      </section>
    </div>
  `,
})
export class EnterpriseAdminPanelComponent implements OnInit {
  private fb = inject(FormBuilder);
  private enterprise = inject(EnterpriseService);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);
  private dialog = inject(MatDialog);

  exportJobs = signal<DataExportJobResponse[]>([]);
  ssoProviders = signal<SsoProviderResponse[]>([]);
  rbacMe = signal<RbacMeResponse | null>(null);
  tenantRoles = signal<TenantRoleResponse[]>([]);
  permissionsCatalog = signal<string[]>([]);
  exportLoading = signal(false);
  exportSubmitting = signal(false);
  ssoSubmitting = signal(false);

  exportColumns = ['export_type', 'status', 'created_at', 'download'];
  ssoColumns = ['name', 'provider_type', 'is_active'];
  rbacColumns = ['code', 'name', 'type', 'permissions', 'actions'];

  exportForm = this.fb.nonNullable.group({
    export_type: ['events', Validators.required],
  });

  ssoForm = this.fb.nonNullable.group({
    name: ['', Validators.required],
    provider_type: ['oidc' as 'oidc' | 'saml', Validators.required],
    issuer_url: [''],
    client_id: ['', Validators.required],
    client_secret: ['', Validators.required],
    email_domains: [''],
    is_active: [false],
  });

  ngOnInit(): void {
    this.reloadRbac();
    this.reloadExportJobs();
    this.reloadSso();
  }

  reloadRbac(): void {
    this.enterprise.getRbacMe().subscribe({
      next: (me) => this.rbacMe.set(me),
    });
    forkJoin({
      roles: this.enterprise.listTenantRoles(),
      catalog: this.enterprise.listRbacPermissions(),
    }).subscribe({
      next: ({ roles, catalog }) => {
        this.tenantRoles.set(roles);
        this.permissionsCatalog.set(catalog.permissions);
      },
    });
  }

  async openRoleDialog(role: TenantRoleResponse | null = null): Promise<void> {
    const { RbacRoleDialogComponent } = await import('./rbac-role-dialog.component');
    const ref = this.dialog.open(RbacRoleDialogComponent, {
      ...APP_M3_DIALOG_DEFAULTS,
      width: '520px',
      data: { role, permissionsCatalog: this.permissionsCatalog() },
    });
    ref.afterClosed().subscribe((saved) => {
      if (saved) this.reloadRbac();
    });
  }

  confirmDeleteRole(role: TenantRoleResponse): void {
    const ref = this.dialog.open(ConfirmDialogComponent, {
      ...APP_M3_DIALOG_DEFAULTS,
      data: {
        title: this.translate.instant('ENTERPRISE.RBAC_DELETE_ROLE'),
        message: this.translate.instant('ENTERPRISE.RBAC_DELETE_ROLE_CONFIRM', { name: role.name }),
        confirmText: this.translate.instant('COMMON.DELETE'),
        color: 'warn' as const,
      },
    });
    ref.afterClosed().subscribe((ok) => {
      if (!ok) return;
      this.enterprise.deleteTenantRole(role.id).subscribe({
        next: () => {
          this.toastr.success(this.translate.instant('ENTERPRISE.RBAC_ROLE_DELETED'));
          this.reloadRbac();
        },
        error: (err) =>
          this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR')),
      });
    });
  }

  reloadExportJobs(): void {
    this.exportLoading.set(true);
    this.enterprise.listExportJobs().subscribe({
      next: (rows) => {
        this.exportJobs.set(rows);
        this.exportLoading.set(false);
      },
      error: () => this.exportLoading.set(false),
    });
  }

  reloadSso(): void {
    this.enterprise.listSsoProviders().subscribe({
      next: (rows) => this.ssoProviders.set(rows),
    });
  }

  exportDownloadUrl(filePath: string | null | undefined): string {
    return resolveApiMediaUrl(filePath) ?? '#';
  }

  requestExport(): void {
    if (this.exportForm.invalid) return;
    this.exportSubmitting.set(true);
    this.enterprise.createExportJob({ export_type: this.exportForm.value.export_type! }).subscribe({
      next: () => {
        this.exportSubmitting.set(false);
        this.toastr.success(this.translate.instant('ENTERPRISE.EXPORT_REQUESTED'));
        this.reloadExportJobs();
      },
      error: (err) => {
        this.exportSubmitting.set(false);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'));
      },
    });
  }

  addSsoProvider(): void {
    if (this.ssoForm.invalid) return;
    const v = this.ssoForm.getRawValue();
    this.ssoSubmitting.set(true);
    const emailDomains = v.email_domains
      ? v.email_domains.split(',').map((d: string) => d.trim()).filter(Boolean)
      : [];
    this.enterprise.createSsoProvider({
      name: v.name,
      provider_type: v.provider_type,
      is_active: v.is_active,
      config: {
        ...(v.issuer_url ? { issuer_url: v.issuer_url } : {}),
        client_id: v.client_id,
        client_secret: v.client_secret,
        ...(emailDomains.length ? { email_domains: emailDomains } : {}),
      },
    }).subscribe({
      next: () => {
        this.ssoSubmitting.set(false);
        this.ssoForm.patchValue({ name: '', issuer_url: '', client_id: '', client_secret: '', email_domains: '' });
        this.toastr.success(this.translate.instant('ENTERPRISE.SSO_ADDED'));
        this.reloadSso();
      },
      error: (err) => {
        this.ssoSubmitting.set(false);
        this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR'));
      },
    });
  }
}
