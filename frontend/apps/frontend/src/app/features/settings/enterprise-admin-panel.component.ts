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
import { EnterpriseService } from '@app/core/services/enterprise.service';
import { DataExportJobResponse, RbacMeResponse, SsoProviderResponse, TenantRoleResponse } from '@app/core/models';
import { resolveApiMediaUrl } from '@app/core/utils/api-media-url';
import {
  buildDataExportFilter,
  EXPORT_EVENT_STATUS_OPTIONS,
  exportTypeSupportsEventFilter,
  formatExportFilterSummary,
} from '@app/core/utils/export-job-filter.util';
import { emailDomainsToString } from '@app/core/utils/sso-provider-config.util';
import { EmptyStateComponent } from '@app/shared/components/empty-state/empty-state.component';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { ConfirmDialogComponent } from '@app/shared/components/confirm-dialog/confirm-dialog.component';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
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
          @if (exportTypeSupportsEventFilter(exportForm.controls.export_type.value)) {
            <mat-form-field ivapField="toolbar" appearance="outline" subscriptSizing="dynamic" class="flex-1 min-w-[160px]">
              <mat-label>{{ 'ENTERPRISE.EXPORT_FILTER_STATUS' | translate }}</mat-label>
              <mat-select formControlName="filter_status">
                <mat-option value="">{{ 'ENTERPRISE.EXPORT_FILTER_ALL' | translate }}</mat-option>
                @for (s of eventStatusOptions; track s) {
                  <mat-option [value]="s">{{ ('EVENT_STATUS.' + s) | translate }}</mat-option>
                }
              </mat-select>
              <mat-hint>{{ 'ENTERPRISE.EXPORT_FILTER_HINT' | translate }}</mat-hint>
            </mat-form-field>
          }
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
              <ng-container matColumnDef="filter">
                <th mat-header-cell *matHeaderCellDef>{{ 'ENTERPRISE.EXPORT_FILTER' | translate }}</th>
                <td mat-cell *matCellDef="let row" class="text-xs">
                  @if (filterSummary(row.filter); as fs) {
                    @if (row.filter?.['status']) {
                      {{ ('EVENT_STATUS.' + fs) | translate }}
                    } @else {
                      <span class="font-mono">{{ fs }}</span>
                    }
                  } @else {
                    <span style="color: var(--text-muted);">{{ 'ENTERPRISE.EXPORT_FILTER_ALL' | translate }}</span>
                  }
                </td>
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
        <div class="flex flex-wrap gap-2">
          <button mat-stroked-button type="button" (click)="openSsoDialog()">
            <mat-icon>add</mat-icon>
            {{ 'ENTERPRISE.SSO_ADD' | translate }}
          </button>
        </div>
        @if (ssoProviders().length) {
          <div class="rounded-xl ivap-panel overflow-x-auto">
            <table mat-table [dataSource]="ssoProviders()" class="w-full min-w-[520px]">
              <ng-container matColumnDef="name">
                <th mat-header-cell *matHeaderCellDef>{{ 'COMMON.NAME' | translate }}</th>
                <td mat-cell *matCellDef="let row">{{ row.name }}</td>
              </ng-container>
              <ng-container matColumnDef="provider_type">
                <th mat-header-cell *matHeaderCellDef>{{ 'ENTERPRISE.SSO_TYPE' | translate }}</th>
                <td mat-cell *matCellDef="let row" class="text-xs uppercase">{{ row.provider_type }}</td>
              </ng-container>
              <ng-container matColumnDef="domains">
                <th mat-header-cell *matHeaderCellDef>{{ 'ENTERPRISE.SSO_EMAIL_DOMAINS' | translate }}</th>
                <td mat-cell *matCellDef="let row" class="text-xs font-mono">{{ ssoDomainsLabel(row) }}</td>
              </ng-container>
              <ng-container matColumnDef="is_active">
                <th mat-header-cell *matHeaderCellDef>{{ 'COMMON.STATUS' | translate }}</th>
                <td mat-cell *matCellDef="let row" class="text-xs">{{ row.is_active ? ('COMMON.ACTIVE' | translate) : ('COMMON.INACTIVE' | translate) }}</td>
              </ng-container>
              <ng-container matColumnDef="actions">
                <th mat-header-cell *matHeaderCellDef class="w-24"></th>
                <td mat-cell *matCellDef="let row" class="text-right whitespace-nowrap">
                  <button mat-icon-button type="button" (click)="openSsoDialog(row)" [attr.aria-label]="'COMMON.EDIT' | translate">
                    <mat-icon>edit</mat-icon>
                  </button>
                  <button mat-icon-button type="button" (click)="confirmDeleteSso(row)" [attr.aria-label]="'COMMON.DELETE' | translate">
                    <mat-icon>delete</mat-icon>
                  </button>
                </td>
              </ng-container>
              <tr mat-header-row *matHeaderRowDef="ssoColumns"></tr>
              <tr mat-row *matRowDef="let row; columns: ssoColumns"></tr>
            </table>
          </div>
        } @else {
          <app-empty-state icon="key" [title]="'ENTERPRISE.SSO_EMPTY' | translate" />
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

  exportColumns = ['export_type', 'filter', 'status', 'created_at', 'download'];
  ssoColumns = ['name', 'provider_type', 'domains', 'is_active', 'actions'];
  rbacColumns = ['code', 'name', 'type', 'permissions', 'actions'];

  readonly eventStatusOptions = EXPORT_EVENT_STATUS_OPTIONS;
  readonly exportTypeSupportsEventFilter = exportTypeSupportsEventFilter;
  readonly filterSummary = formatExportFilterSummary;

  exportForm = this.fb.nonNullable.group({
    export_type: ['events', Validators.required],
    filter_status: ['' as string],
  });

  readonly ssoDomainsLabel = (row: SsoProviderResponse): string => {
    const label = emailDomainsToString(row.config?.['email_domains']);
    return label || '—';
  };

  ngOnInit(): void {
    this.reloadRbac();
    this.reloadExportJobs();
    this.reloadSso();
    this.exportForm.controls.export_type.valueChanges.subscribe(() => {
      if (!exportTypeSupportsEventFilter(this.exportForm.controls.export_type.value)) {
        this.exportForm.patchValue({ filter_status: '' });
      }
    });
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

  async openSsoDialog(provider: SsoProviderResponse | null = null): Promise<void> {
    const { SsoProviderDialogComponent } = await import('./sso-provider-dialog.component');
    const ref = this.dialog.open(SsoProviderDialogComponent, {
      ...APP_M3_DIALOG_DEFAULTS,
      width: '560px',
      data: { provider },
    });
    ref.afterClosed().subscribe((saved) => {
      if (saved) this.reloadSso();
    });
  }

  confirmDeleteSso(provider: SsoProviderResponse): void {
    const ref = this.dialog.open(ConfirmDialogComponent, {
      ...APP_M3_DIALOG_DEFAULTS,
      data: {
        title: this.translate.instant('ENTERPRISE.SSO_DELETE'),
        message: this.translate.instant('ENTERPRISE.SSO_DELETE_CONFIRM', { name: provider.name }),
        confirmText: this.translate.instant('COMMON.DELETE'),
        color: 'warn' as const,
      },
    });
    ref.afterClosed().subscribe((ok) => {
      if (!ok) return;
      this.enterprise.deleteSsoProvider(provider.id).subscribe({
        next: () => {
          this.toastr.success(this.translate.instant('ENTERPRISE.SSO_DELETED'));
          this.reloadSso();
        },
        error: (err) =>
          this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR')),
      });
    });
  }

  requestExport(): void {
    if (this.exportForm.invalid) return;
    this.exportSubmitting.set(true);
    const raw = this.exportForm.getRawValue();
    const filter = buildDataExportFilter(raw.export_type, raw.filter_status);
    this.enterprise
      .createExportJob({
        export_type: raw.export_type,
        filter,
      })
      .subscribe({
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
}
