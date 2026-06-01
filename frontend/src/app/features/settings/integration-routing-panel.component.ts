import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { DatePipe } from '@angular/common';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatDialog } from '@angular/material/dialog';
import { ToastrService } from 'ngx-toastr';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { finalize } from 'rxjs';

import {
  IntegrationDeliveryResponse,
  IntegrationEndpointResponse,
  IntegrationEndpointUpsert,
  PipelineResponse,
} from '../../core/models';
import { EnterpriseService } from '../../core/services/enterprise.service';
import { PipelineService } from '../../core/services/pipeline.service';
import { SystemFeaturesService } from '../../core/services/system-features.service';
import { APP_DIALOG_DEFAULTS } from '../../core/dialog/app-dialog-defaults';
import { ConfirmDialogComponent } from '../../shared/components/confirm-dialog/confirm-dialog.component';

@Component({
  selector: 'app-integration-routing-panel',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    DatePipe,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatSlideToggleModule,
    MatButtonModule,
    MatIconModule,
    MatTableModule,
    MatTooltipModule,
    MatProgressBarModule,
    TranslateModule,
  ],
  template: `
    @if (!dataIntegrationEnabled()) {
      <div class="rounded-xl border border-border bg-card p-6 text-sm text-secondary">
        {{ 'INTEGRATION.DISABLED_FLAG' | translate }}
      </div>
    } @else {
    <div class="space-y-6">
      <div class="flex items-center justify-between gap-4 flex-wrap">
        <div>
          <h3 class="text-lg font-medium text-primary m-0">{{ 'INTEGRATION.TITLE' | translate }}</h3>
          <p class="text-sm text-secondary m-0">{{ 'INTEGRATION.SUBTITLE' | translate }}</p>
        </div>
        <button mat-stroked-button class="btn-cyber-secondary" type="button" (click)="startCreate()">
          <mat-icon>add</mat-icon>
          {{ 'INTEGRATION.NEW' | translate }}
        </button>
      </div>

      <div class="rounded-xl overflow-hidden border border-border bg-card">
        <table mat-table [dataSource]="integrations()" class="w-full">
          <ng-container matColumnDef="name">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">{{ 'COMMON.NAME' | translate }}</th>
            <td mat-cell *matCellDef="let row">
              <div class="font-medium">{{ row.name }}</div>
              <div class="text-[11px] text-muted">{{ row.endpoint_url }}</div>
            </td>
          </ng-container>
          <ng-container matColumnDef="pipelines">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">{{ 'INTEGRATION.COL_PIPELINES' | translate }}</th>
            <td mat-cell *matCellDef="let row" class="text-xs">
              {{ pipelineFilterLabel(row) }}
            </td>
          </ng-container>
          <ng-container matColumnDef="status">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">{{ 'COMMON.STATUS' | translate }}</th>
            <td mat-cell *matCellDef="let row" class="text-xs">
              {{ row.enabled ? ('COMMON.ACTIVE' | translate) : ('COMMON.INACTIVE' | translate) }}
            </td>
          </ng-container>
          <ng-container matColumnDef="updated_at">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">{{ 'SETTINGS.COL_CREATED' | translate }}</th>
            <td mat-cell *matCellDef="let row" class="text-xs whitespace-nowrap">{{ row.updated_at | date:'short' }}</td>
          </ng-container>
          <ng-container matColumnDef="actions">
            <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase text-right">{{ 'COMMON.ACTIONS' | translate }}</th>
            <td mat-cell *matCellDef="let row" class="text-right whitespace-nowrap">
              <button mat-icon-button type="button" (click)="edit(row)" [matTooltip]="'COMMON.EDIT' | translate">
                <mat-icon>edit</mat-icon>
              </button>
              <button mat-icon-button type="button" (click)="previewRow(row)" [matTooltip]="'INTEGRATION.PREVIEW' | translate">
                <mat-icon>visibility</mat-icon>
              </button>
              <button mat-icon-button type="button" (click)="sendTest(row)" [matTooltip]="'INTEGRATION.TEST_SEND' | translate">
                <mat-icon>send</mat-icon>
              </button>
              <button mat-icon-button color="warn" type="button" (click)="remove(row)" [matTooltip]="'COMMON.DELETE' | translate">
                <mat-icon>delete</mat-icon>
              </button>
            </td>
          </ng-container>
          <tr mat-header-row *matHeaderRowDef="columns"></tr>
          <tr mat-row *matRowDef="let row; columns: columns"></tr>
        </table>
      </div>

      <form [formGroup]="form" (ngSubmit)="save()" class="space-y-4 rounded-xl border border-border p-4 bg-card">
        <div class="text-sm font-medium text-primary">
          {{ editingId() ? ('INTEGRATION.EDIT_TITLE' | translate) : ('INTEGRATION.CREATE_TITLE' | translate) }}
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <mat-form-field appearance="outline" class="w-full dense-field">
            <mat-label>{{ 'COMMON.NAME' | translate }}</mat-label>
            <input matInput formControlName="name" />
          </mat-form-field>
          <mat-form-field appearance="outline" class="w-full dense-field">
            <mat-label>{{ 'INTEGRATION.ENDPOINT_URL' | translate }}</mat-label>
            <input matInput formControlName="endpoint_url" />
          </mat-form-field>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <mat-form-field appearance="outline" class="w-full dense-field">
            <mat-label>{{ 'INTEGRATION.AUTH_TYPE' | translate }}</mat-label>
            <mat-select formControlName="auth_type">
              <mat-option value="none">none</mat-option>
              <mat-option value="bearer">bearer</mat-option>
              <mat-option value="basic">basic</mat-option>
              <mat-option value="hmac">hmac</mat-option>
            </mat-select>
          </mat-form-field>
          <mat-form-field appearance="outline" class="w-full dense-field">
            <mat-label>{{ 'INTEGRATION.PAYLOAD_MODE' | translate }}</mat-label>
            <mat-select formControlName="payload_mode">
              <mat-option value="canonical_v1">canonical_v1</mat-option>
              <mat-option value="mapped_v1">mapped_v1</mat-option>
            </mat-select>
          </mat-form-field>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
          <mat-form-field appearance="outline" class="w-full dense-field">
            <mat-label>{{ 'INTEGRATION.TOKEN' | translate }}</mat-label>
            <input matInput formControlName="token" />
          </mat-form-field>
          <mat-form-field appearance="outline" class="w-full dense-field">
            <mat-label>{{ 'INTEGRATION.USERNAME' | translate }}</mat-label>
            <input matInput formControlName="username" />
          </mat-form-field>
          <mat-form-field appearance="outline" class="w-full dense-field">
            <mat-label>{{ 'INTEGRATION.PASSWORD_OR_SECRET' | translate }}</mat-label>
            <input matInput formControlName="password_or_secret" />
          </mat-form-field>
        </div>

        <mat-form-field appearance="outline" class="w-full dense-field">
          <mat-label>{{ 'INTEGRATION.PIPELINES' | translate }}</mat-label>
          <mat-select formControlName="pipeline_ids" multiple>
            @for (p of pipelines(); track p.id) {
              <mat-option [value]="p.id">{{ p.camera_name || p.id }} — {{ p.model_name || '-' }}</mat-option>
            }
          </mat-select>
        </mat-form-field>

        <mat-form-field appearance="outline" class="w-full dense-field">
          <mat-label>{{ 'INTEGRATION.EVENT_TYPES' | translate }}</mat-label>
          <input matInput formControlName="event_types" [placeholder]="'face_recognition, smoke_alarm'" />
        </mat-form-field>

        <mat-form-field appearance="outline" class="w-full dense-field">
          <mat-label>{{ 'INTEGRATION.SEVERITIES' | translate }}</mat-label>
          <input matInput formControlName="severities" [placeholder]="'high, critical'" />
        </mat-form-field>

        <mat-form-field appearance="outline" class="w-full dense-field">
          <mat-label>{{ 'INTEGRATION.CUSTOM_HEADERS' | translate }}</mat-label>
          <textarea
            matInput
            rows="3"
            formControlName="custom_headers_json"
            [placeholder]="customHeadersPlaceholder"
          ></textarea>
          <mat-hint>{{ 'INTEGRATION.JSON_HINT' | translate }}</mat-hint>
        </mat-form-field>

        <mat-form-field appearance="outline" class="w-full dense-field">
          <mat-label>{{ 'INTEGRATION.MAPPING_PROFILE' | translate }}</mat-label>
          <textarea
            matInput
            rows="6"
            formControlName="mapping_profile_json"
            [placeholder]="mappingProfilePlaceholder"
          ></textarea>
          <mat-hint>{{ 'INTEGRATION.MAPPING_HINT' | translate }}</mat-hint>
        </mat-form-field>

        <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
          <mat-form-field appearance="outline" class="w-full dense-field">
            <mat-label>{{ 'INTEGRATION.TIMEOUT_SECONDS' | translate }}</mat-label>
            <input matInput type="number" min="1" max="120" formControlName="timeout_seconds" />
          </mat-form-field>
          <mat-form-field appearance="outline" class="w-full dense-field">
            <mat-label>{{ 'INTEGRATION.MAX_ATTEMPTS' | translate }}</mat-label>
            <input matInput type="number" min="1" max="20" formControlName="max_attempts" />
          </mat-form-field>
          <mat-form-field appearance="outline" class="w-full dense-field">
            <mat-label>{{ 'INTEGRATION.BACKOFF_SECONDS' | translate }}</mat-label>
            <input matInput type="number" min="1" max="300" formControlName="backoff_seconds" />
          </mat-form-field>
        </div>

        <div class="flex items-center justify-between gap-4 flex-wrap">
          <mat-slide-toggle formControlName="enabled">{{ 'COMMON.ACTIVE' | translate }}</mat-slide-toggle>
          <div class="flex gap-2 flex-wrap justify-end">
            @if (editingId()) {
              <button
                mat-stroked-button
                type="button"
                class="btn-cyber-secondary"
                (click)="previewCurrent()"
                [disabled]="previewing()"
              >
                <mat-icon>visibility</mat-icon>
                {{ 'INTEGRATION.PREVIEW' | translate }}
              </button>
            }
            <button mat-stroked-button type="button" class="btn-cyber-secondary" (click)="resetForm()">
              {{ 'COMMON.CANCEL' | translate }}
            </button>
            <button mat-flat-button type="submit" class="btn-cyber-primary" [disabled]="saving()">
              <mat-icon>save</mat-icon>
              {{ 'COMMON.SAVE' | translate }}
            </button>
          </div>
        </div>
      </form>

      @if (previewResult()) {
        <div class="rounded-xl border border-border p-4 bg-card space-y-3">
          <div class="text-sm font-medium text-primary">{{ 'INTEGRATION.PREVIEW_RESULT' | translate }}</div>
          <div>
            <div class="text-xs text-secondary mb-1">{{ 'INTEGRATION.PREVIEW_CANONICAL' | translate }}</div>
            <pre class="text-xs overflow-auto max-h-48 p-3 rounded-lg bg-[var(--bg-elevated)] border border-border">{{ previewResult()!.canonical_json }}</pre>
          </div>
          <div>
            <div class="text-xs text-secondary mb-1">{{ 'INTEGRATION.PREVIEW_OUTBOUND' | translate }}</div>
            <pre class="text-xs overflow-auto max-h-48 p-3 rounded-lg bg-[var(--bg-elevated)] border border-border">{{ previewResult()!.outbound_json }}</pre>
          </div>
        </div>
      }

      <div class="space-y-3 rounded-xl border border-border p-4 bg-card">
        <div class="flex items-center justify-between gap-4 flex-wrap">
          <div>
            <h4 class="text-sm font-semibold text-primary m-0">{{ 'INTEGRATION.LOGS_TITLE' | translate }}</h4>
            <p class="text-xs text-secondary m-0">{{ 'INTEGRATION.LOGS_SUBTITLE' | translate }}</p>
          </div>
          <div class="flex items-center gap-2">
            <button
              mat-stroked-button
              class="btn-cyber-secondary btn-cyber-sm"
              type="button"
              (click)="retryFilteredDeliveries()"
              [disabled]="loadingLogs() || !hasRetryableDeliveries()"
              [matTooltip]="hasRetryableDeliveries() ? ('INTEGRATION.RETRY_FILTERED' | translate) : ('INTEGRATION.RETRY_FILTERED_DISABLED' | translate)"
            >
              <mat-icon>replay</mat-icon>
              {{ 'INTEGRATION.RETRY_FILTERED' | translate }}
            </button>
            <button mat-stroked-button class="btn-cyber-secondary btn-cyber-sm" type="button" (click)="loadDeliveries()">
              <mat-icon>refresh</mat-icon>
              {{ 'COMMON.REFRESH' | translate }}
            </button>
          </div>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
          <mat-form-field appearance="outline" class="w-full dense-field">
            <mat-label>{{ 'INTEGRATION.LOGS_DESTINATION' | translate }}</mat-label>
            <mat-select [value]="selectedLogIntegrationId()" (valueChange)="onLogIntegrationChange($event)">
              <mat-option value="">{{ 'INTEGRATION.ALL_DESTINATIONS' | translate }}</mat-option>
              @for (i of integrations(); track i.id) {
                <mat-option [value]="i.id">{{ i.name }}</mat-option>
              }
            </mat-select>
          </mat-form-field>
          <mat-form-field appearance="outline" class="w-full dense-field">
            <mat-label>{{ 'INTEGRATION.LOGS_STATUS' | translate }}</mat-label>
            <mat-select [value]="selectedLogStatus()" (valueChange)="onLogStatusChange($event)">
              <mat-option value="">{{ 'COMMON.ALL' | translate }}</mat-option>
              <mat-option value="pending">pending</mat-option>
              <mat-option value="success">success</mat-option>
              <mat-option value="failed">failed</mat-option>
              <mat-option value="dead_letter">dead_letter</mat-option>
            </mat-select>
          </mat-form-field>
        </div>

        <div class="text-xs" [class.text-amber-400]="retryableCount() > 0" [class.text-secondary]="retryableCount() === 0">
          {{ 'INTEGRATION.LOGS_RETRYABLE_SUMMARY' | translate: { retryable: retryableCount(), total: deliveries().length } }}
        </div>

        <div class="rounded-xl overflow-hidden border border-border bg-card">
          @if (loadingLogs()) {
            <mat-progress-bar mode="indeterminate" />
          }
          <table mat-table [dataSource]="deliveries()" class="w-full">
            <ng-container matColumnDef="endpoint">
              <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">{{ 'INTEGRATION.COL_DESTINATION' | translate }}</th>
              <td mat-cell *matCellDef="let row" class="text-xs">{{ endpointName(row.integration_endpoint_id) }}</td>
            </ng-container>
            <ng-container matColumnDef="status">
              <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">{{ 'COMMON.STATUS' | translate }}</th>
              <td mat-cell *matCellDef="let row" class="text-xs">{{ row.status }}</td>
            </ng-container>
            <ng-container matColumnDef="attempt">
              <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">{{ 'INTEGRATION.COL_ATTEMPT' | translate }}</th>
              <td mat-cell *matCellDef="let row" class="text-xs">{{ row.attempt_count }}</td>
            </ng-container>
            <ng-container matColumnDef="response">
              <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">{{ 'INTEGRATION.COL_RESPONSE' | translate }}</th>
              <td mat-cell *matCellDef="let row" class="text-xs">
                @if (row.response_status != null) {
                  {{ row.response_status }}
                } @else {
                  —
                }
              </td>
            </ng-container>
            <ng-container matColumnDef="created_at">
              <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">{{ 'INTEGRATION.COL_CREATED_AT' | translate }}</th>
              <td mat-cell *matCellDef="let row" class="text-xs whitespace-nowrap">{{ row.created_at | date:'short' }}</td>
            </ng-container>
            <ng-container matColumnDef="detail">
              <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase">{{ 'INTEGRATION.COL_DETAIL' | translate }}</th>
              <td mat-cell *matCellDef="let row" class="text-xs truncate max-w-xs">
                {{ row.error_detail || row.response_body_snippet || '—' }}
              </td>
            </ng-container>
            <ng-container matColumnDef="actions">
              <th mat-header-cell *matHeaderCellDef class="!text-xs uppercase text-right">{{ 'COMMON.ACTIONS' | translate }}</th>
              <td mat-cell *matCellDef="let row" class="text-right">
                <button
                  mat-icon-button
                  type="button"
                  (click)="retryDelivery(row)"
                  [disabled]="!canRetry(row)"
                  [matTooltip]="'INTEGRATION.RETRY' | translate"
                >
                  <mat-icon>replay</mat-icon>
                </button>
              </td>
            </ng-container>
            <tr mat-header-row *matHeaderRowDef="deliveryColumns"></tr>
            <tr mat-row *matRowDef="let row; columns: deliveryColumns"></tr>
          </table>
          @if (!loadingLogs() && !deliveries().length) {
            <div class="text-xs text-muted py-4 text-center">{{ 'INTEGRATION.LOGS_EMPTY' | translate }}</div>
          }
        </div>
      </div>
    </div>
    }
  `,
})
export class IntegrationRoutingPanelComponent implements OnInit {
  private enterprise = inject(EnterpriseService);
  private pipelinesApi = inject(PipelineService);
  private systemFeatures = inject(SystemFeaturesService);
  private fb = inject(FormBuilder);
  private dialog = inject(MatDialog);
  private toastr = inject(ToastrService);
  private translate = inject(TranslateService);

  columns = ['name', 'pipelines', 'status', 'updated_at', 'actions'];
  integrations = signal<IntegrationEndpointResponse[]>([]);
  pipelines = signal<PipelineResponse[]>([]);
  deliveries = signal<IntegrationDeliveryResponse[]>([]);
  editingId = signal<string | null>(null);
  dataIntegrationEnabled = signal(true);
  saving = signal(false);
  previewing = signal(false);
  previewResult = signal<{ canonical_json: string; outbound_json: string } | null>(null);
  readonly mappingProfilePlaceholder =
    '{"field_map":{"payload.eventId":"event.id","payload.type":"event.type"}}';
  readonly customHeadersPlaceholder = '{"X-Source": "ivap"}';
  loadingLogs = signal(false);
  selectedLogIntegrationId = signal('');
  selectedLogStatus = signal('');

  form = this.fb.group({
    name: [''],
    endpoint_url: [''],
    auth_type: ['none'],
    payload_mode: ['canonical_v1'],
    token: [''],
    username: [''],
    password_or_secret: [''],
    pipeline_ids: [[] as string[]],
    event_types: [''],
    severities: [''],
    timeout_seconds: [10],
    max_attempts: [5],
    backoff_seconds: [2],
    custom_headers_json: [''],
    mapping_profile_json: [''],
    enabled: [true],
  });
  deliveryColumns = ['endpoint', 'status', 'attempt', 'response', 'created_at', 'detail', 'actions'];

  ngOnInit(): void {
    this.systemFeatures.ensureLoaded();
    this.systemFeatures.refresh().subscribe(() => {
      this.dataIntegrationEnabled.set(this.systemFeatures.dataIntegration());
      if (this.dataIntegrationEnabled()) {
        this.loadAll();
      }
    });
  }

  loadAll(): void {
    if (!this.dataIntegrationEnabled()) return;
    this.enterprise.listIntegrations(true).subscribe({
      next: (rows) => {
        this.integrations.set(rows);
        this.loadDeliveries();
      },
      error: (err) => this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR')),
    });
    this.pipelinesApi.list().subscribe({
      next: (rows) => this.pipelines.set(rows),
      error: () => this.pipelines.set([]),
    });
  }

  loadDeliveries(): void {
    this.loadingLogs.set(true);
    this.enterprise
      .listIntegrationDeliveries({
        integrationId: this.selectedLogIntegrationId() || undefined,
        status: this.selectedLogStatus() || undefined,
        limit: 100,
      })
      .pipe(finalize(() => this.loadingLogs.set(false)))
      .subscribe({
        next: (rows) => this.deliveries.set(rows),
        error: (err) => this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR')),
      });
  }

  onLogIntegrationChange(value: string): void {
    this.selectedLogIntegrationId.set(String(value || ''));
    this.loadDeliveries();
  }

  onLogStatusChange(value: string): void {
    this.selectedLogStatus.set(String(value || ''));
    this.loadDeliveries();
  }

  startCreate(): void {
    this.editingId.set(null);
    this.previewResult.set(null);
    this.resetForm();
  }

  edit(row: IntegrationEndpointResponse): void {
    this.editingId.set(row.id);
    this.previewResult.set(null);
    const eventFilter = (row.event_filter ?? {}) as Record<string, unknown>;
    const eventTypes = Array.isArray(eventFilter['event_types']) ? (eventFilter['event_types'] as string[]).join(', ') : '';
    const severities = Array.isArray(eventFilter['severities']) ? (eventFilter['severities'] as string[]).join(', ') : '';
    const pipelineIds = Array.isArray(eventFilter['pipeline_ids']) ? (eventFilter['pipeline_ids'] as string[]) : [];
    this.form.patchValue({
      name: row.name,
      endpoint_url: row.endpoint_url,
      auth_type: row.auth_type,
      payload_mode: row.payload_mode,
      pipeline_ids: pipelineIds,
      event_types: eventTypes,
      severities,
      timeout_seconds: row.timeout_seconds ?? 10,
      max_attempts: row.max_attempts ?? 5,
      backoff_seconds: row.backoff_seconds ?? 2,
      enabled: row.enabled,
      token: '',
      username: '',
      password_or_secret: '',
      custom_headers_json: this.stringifyJson(row.custom_headers),
      mapping_profile_json: this.stringifyJson(row.mapping_profile),
    });
  }

  resetForm(): void {
    this.form.reset({
      name: '',
      endpoint_url: '',
      auth_type: 'none',
      payload_mode: 'canonical_v1',
      token: '',
      username: '',
      password_or_secret: '',
      pipeline_ids: [],
      event_types: '',
      severities: '',
      timeout_seconds: 10,
      max_attempts: 5,
      backoff_seconds: 2,
      custom_headers_json: '',
      mapping_profile_json: '',
      enabled: true,
    });
    this.previewResult.set(null);
  }

  save(): void {
    const raw = this.form.getRawValue();
    const authType = raw.auth_type || 'none';
    const eventTypes = String(raw.event_types || '')
      .split(/[,;\s]+/)
      .map((v) => v.trim())
      .filter(Boolean);
    const severities = String(raw.severities || '')
      .split(/[,;\s]+/)
      .map((v) => v.trim())
      .filter(Boolean);

    const eventFilter: Record<string, unknown> = {};
    if ((raw.pipeline_ids ?? []).length) {
      eventFilter['pipeline_ids'] = raw.pipeline_ids;
    }
    if (eventTypes.length) {
      eventFilter['event_types'] = eventTypes;
    }
    if (severities.length) {
      eventFilter['severities'] = severities;
    }

    let customHeaders: Record<string, unknown> | null = null;
    let mappingProfile: Record<string, unknown> | null = null;
    try {
      customHeaders = this.parseJsonObject(raw.custom_headers_json, 'INTEGRATION.INVALID_CUSTOM_HEADERS');
      mappingProfile = this.parseJsonObject(raw.mapping_profile_json, 'INTEGRATION.INVALID_MAPPING');
    } catch {
      return;
    }

    const payload: IntegrationEndpointUpsert = {
      name: String(raw.name || '').trim(),
      endpoint_url: String(raw.endpoint_url || '').trim(),
      enabled: !!raw.enabled,
      auth_type: authType,
      payload_mode: String(raw.payload_mode || 'canonical_v1'),
      event_filter: Object.keys(eventFilter).length ? eventFilter : null,
      auth_config: this.buildAuthConfig(authType, raw),
      custom_headers: customHeaders,
      mapping_profile: mappingProfile,
      timeout_seconds: Math.min(120, Math.max(1, Number(raw.timeout_seconds) || 10)),
      max_attempts: Math.min(20, Math.max(1, Number(raw.max_attempts) || 5)),
      backoff_seconds: Math.min(300, Math.max(1, Number(raw.backoff_seconds) || 2)),
    };

    if (!payload.name || !payload.endpoint_url) {
      this.toastr.warning(this.translate.instant('INTEGRATION.REQUIRED_FIELDS'));
      return;
    }

    this.saving.set(true);
    const done = () => {
      this.saving.set(false);
      this.editingId.set(null);
      this.resetForm();
      this.loadAll();
    };
    const req$ = this.editingId()
      ? this.enterprise.updateIntegration(this.editingId() as string, payload)
      : this.enterprise.createIntegration(payload);
    req$.pipe(finalize(() => this.saving.set(false))).subscribe({
      next: () => {
        this.toastr.success(this.translate.instant('INTEGRATION.SAVED'));
        done();
      },
      error: (err) => this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR')),
    });
  }

  remove(row: IntegrationEndpointResponse): void {
    this.enterprise.deleteIntegration(row.id).subscribe({
      next: () => {
        this.toastr.success(this.translate.instant('INTEGRATION.DELETED'));
        this.loadAll();
      },
      error: (err) => this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR')),
    });
  }

  previewRow(row: IntegrationEndpointResponse): void {
    this.previewing.set(true);
    this.enterprise
      .previewIntegration(row.id)
      .pipe(finalize(() => this.previewing.set(false)))
      .subscribe({
        next: (res) => this.showPreview(res.canonical_payload, res.outbound_payload),
        error: (err) => this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR')),
      });
  }

  previewCurrent(): void {
    const id = this.editingId();
    if (!id) {
      this.toastr.warning(this.translate.instant('INTEGRATION.PREVIEW_SAVE_FIRST'));
      return;
    }
    this.previewRow({ id } as IntegrationEndpointResponse);
  }

  sendTest(row: IntegrationEndpointResponse): void {
    this.enterprise.sendIntegrationTest(row.id).subscribe({
      next: (res) => {
        if (res.success) {
          this.toastr.success(`${this.translate.instant('INTEGRATION.TEST_OK')} (${Math.round(res.latency_ms)} ms)`);
        } else {
          this.toastr.warning(res.detail || this.translate.instant('INTEGRATION.TEST_FAIL'));
        }
      },
      error: (err) => this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR')),
    });
  }

  pipelineFilterLabel(row: IntegrationEndpointResponse): string {
    const filter = (row.event_filter ?? {}) as Record<string, unknown>;
    const ids = Array.isArray(filter['pipeline_ids']) ? (filter['pipeline_ids'] as string[]) : [];
    if (!ids.length) return this.translate.instant('INTEGRATION.ALL_PIPELINES');
    return this.translate.instant('INTEGRATION.PIPELINES_COUNT', { count: ids.length });
  }

  endpointName(endpointId: string): string {
    const row = this.integrations().find((it) => it.id === endpointId);
    return row?.name || endpointId;
  }

  canRetry(row: IntegrationDeliveryResponse): boolean {
    const status = String(row.status || '').toLowerCase();
    return status === 'failed' || status === 'dead_letter';
  }

  hasRetryableDeliveries(): boolean {
    return this.deliveries().some((row) => this.canRetry(row));
  }

  retryableCount(): number {
    return this.deliveries().filter((row) => this.canRetry(row)).length;
  }

  retryDelivery(row: IntegrationDeliveryResponse): void {
    if (!this.canRetry(row)) return;
    this.enterprise.retryIntegrationDelivery(row.id).subscribe({
      next: () => {
        this.toastr.success(this.translate.instant('INTEGRATION.RETRY_QUEUED'));
        this.loadDeliveries();
      },
      error: (err) => this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR')),
    });
  }

  retryFilteredDeliveries(): void {
    this.dialog
      .open(ConfirmDialogComponent, {
        ...APP_DIALOG_DEFAULTS,
        data: {
          title: this.translate.instant('INTEGRATION.RETRY_FILTERED_CONFIRM_TITLE'),
          message: this.translate.instant('INTEGRATION.RETRY_FILTERED_CONFIRM_MSG'),
          confirmText: this.translate.instant('INTEGRATION.RETRY_FILTERED'),
          color: 'warn',
          icon: 'warning',
        },
      })
      .afterClosed()
      .subscribe((ok) => {
        if (!ok) return;
        this.enterprise
          .retryIntegrationDeliveriesBulk({
            integrationId: this.selectedLogIntegrationId() || undefined,
            status: this.selectedLogStatus() || undefined,
            limit: 100,
          })
          .subscribe({
            next: (res) => {
              this.toastr.success(
                this.translate.instant('INTEGRATION.RETRY_FILTERED_QUEUED', { count: res.retried_count }),
              );
              this.loadDeliveries();
            },
            error: (err) => this.toastr.error(err.error?.detail || this.translate.instant('TOAST.ERROR')),
          });
      });
  }

  private showPreview(
    canonical: Record<string, unknown>,
    outbound: Record<string, unknown>,
  ): void {
    this.previewResult.set({
      canonical_json: JSON.stringify(canonical, null, 2),
      outbound_json: JSON.stringify(outbound, null, 2),
    });
  }

  private stringifyJson(value: Record<string, unknown> | null | undefined): string {
    if (!value || !Object.keys(value).length) return '';
    return JSON.stringify(value, null, 2);
  }

  private parseJsonObject(
    raw: string | null | undefined,
    errorKey: string,
  ): Record<string, unknown> | null {
    const text = String(raw ?? '').trim();
    if (!text) return null;
    try {
      const parsed = JSON.parse(text) as unknown;
      if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
        throw new Error('not an object');
      }
      return parsed as Record<string, unknown>;
    } catch {
      this.toastr.warning(this.translate.instant(errorKey));
      throw new Error('invalid json');
    }
  }

  private buildAuthConfig(authType: string, raw: ReturnType<typeof this.form.getRawValue>): Record<string, unknown> | null {
    if (authType === 'bearer') {
      const token = String(raw.token || '').trim();
      return token ? { token } : null;
    }
    if (authType === 'basic') {
      const username = String(raw.username || '').trim();
      const password = String(raw.password_or_secret || '');
      return username || password ? { username, password } : null;
    }
    if (authType === 'hmac') {
      const secret = String(raw.password_or_secret || '').trim();
      return secret ? { secret } : null;
    }
    return null;
  }
}
