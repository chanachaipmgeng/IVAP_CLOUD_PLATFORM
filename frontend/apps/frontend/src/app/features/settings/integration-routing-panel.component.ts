import { Component, OnInit, computed, inject, signal } from '@angular/core';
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
  IntegrationTemplateResponse,
  PipelineResponse,
} from '@app/core/models';
import { EnterpriseService } from '@app/core/services/enterprise.service';
import { PipelineService } from '@app/core/services/pipeline.service';
import { SystemFeaturesService } from '@app/core/services/system-features.service';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { ConfirmDialogComponent } from '@app/shared/components/confirm-dialog/confirm-dialog.component';
import { IvapFormFieldDirective } from '@app/shared/components/ivap-form-field/ivap-form-field.directive';
import { formatApiError } from '@app/core/utils/format-api-error';
import {
  INTEGRATION_CANONICAL_FIELDS,
  IntegrationCanonicalField,
} from '@app/core/constants/integration-canonical-fields';

@Component({
  selector: 'app-integration-routing-panel',
  standalone: true,
  host: { class: 'ivap-m3-native block' },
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
    IvapFormFieldDirective,
  ],
  template: `
    @if (!dataIntegrationEnabled()) {
      <div class="ivap-panel ivap-panel-body text-sm text-secondary">
        {{ 'INTEGRATION.DISABLED_FLAG' | translate }}
      </div>
    } @else {
    <div class="ivap-m3-native ivap-page-stack">
      <div class="flex items-center justify-between gap-4 flex-wrap">
        <div>
          <h3 class="text-lg font-medium text-primary m-0">{{ 'INTEGRATION.TITLE' | translate }}</h3>
          <p class="text-sm text-secondary m-0">{{ 'INTEGRATION.SUBTITLE' | translate }}</p>
        </div>
        <button mat-flat-button color="primary" type="button" (click)="startCreate()">
          <mat-icon>add</mat-icon>
          {{ 'INTEGRATION.NEW' | translate }}
        </button>
      </div>

      <div class="rounded-xl ivap-panel overflow-x-auto">
        <table mat-table [dataSource]="integrations()" class="w-full min-w-[640px]">
          <ng-container matColumnDef="name">
            <th mat-header-cell *matHeaderCellDef>{{ 'COMMON.NAME' | translate }}</th>
            <td mat-cell *matCellDef="let row">
              <div class="font-medium">{{ row.name }}</div>
              <div class="text-[11px] text-muted">{{ row.transport_type || 'http_webhook' }} · {{ row.media_delivery_mode || 'url' }} · {{ row.endpoint_url }}</div>
            </td>
          </ng-container>
          <ng-container matColumnDef="pipelines">
            <th mat-header-cell *matHeaderCellDef>{{ 'INTEGRATION.COL_PIPELINES' | translate }}</th>
            <td mat-cell *matCellDef="let row" class="text-xs">
              {{ pipelineFilterLabel(row) }}
            </td>
          </ng-container>
          <ng-container matColumnDef="status">
            <th mat-header-cell *matHeaderCellDef>{{ 'COMMON.STATUS' | translate }}</th>
            <td mat-cell *matCellDef="let row" class="text-xs">
              {{ row.enabled ? ('COMMON.ACTIVE' | translate) : ('COMMON.INACTIVE' | translate) }}
            </td>
          </ng-container>
          <ng-container matColumnDef="updated_at">
            <th mat-header-cell *matHeaderCellDef>{{ 'SETTINGS.COL_CREATED' | translate }}</th>
            <td mat-cell *matCellDef="let row" class="text-xs whitespace-nowrap">{{ row.updated_at | date:'short' }}</td>
          </ng-container>
          <ng-container matColumnDef="actions">
            <th mat-header-cell *matHeaderCellDef class="text-right">{{ 'COMMON.ACTIONS' | translate }}</th>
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

      <form [formGroup]="form" (ngSubmit)="save()" class="space-y-4 ivap-panel ivap-panel-body">
        <div class="text-sm font-medium text-primary">
          {{ editingId() ? ('INTEGRATION.EDIT_TITLE' | translate) : ('INTEGRATION.CREATE_TITLE' | translate) }}
        </div>

        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
          <mat-label>{{ 'INTEGRATION.TEMPLATE' | translate }}</mat-label>
          <mat-select [value]="selectedTemplate()" (valueChange)="applyTemplate($event)">
            <mat-option value="">{{ 'INTEGRATION.TEMPLATE_NONE' | translate }}</mat-option>
            @for (tpl of templates(); track tpl.code) {
              <mat-option [value]="tpl.code">{{ templateLabel(tpl.code) }}</mat-option>
            }
          </mat-select>
          <mat-hint>{{ 'INTEGRATION.TEMPLATE_HINT' | translate }}</mat-hint>
        </mat-form-field>
        @if (selectedTemplate() === 'gate_open') {
          <p class="text-xs text-secondary m-0">{{ 'INTEGRATION.TEMPLATE_GATE_HINT' | translate }}</p>
        }
        @if (showBlacklistIds()) {
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
            <mat-label>{{ 'INTEGRATION.BLACKLIST_PERSON_IDS' | translate }}</mat-label>
            <input
              matInput
              [value]="blacklistPersonIds()"
              (input)="blacklistPersonIds.set($any($event.target).value)"
            />
            <mat-hint>{{ 'INTEGRATION.BLACKLIST_PERSON_IDS_HINT' | translate }}</mat-hint>
          </mat-form-field>
        }

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
            <mat-label>{{ 'COMMON.NAME' | translate }}</mat-label>
            <input matInput formControlName="name" />
          </mat-form-field>
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
            <mat-label>{{ 'INTEGRATION.TRANSPORT_TYPE' | translate }}</mat-label>
            <mat-select formControlName="transport_type">
              <mat-option value="http_webhook">http_webhook</mat-option>
              <mat-option value="kafka_topic" [disabled]="!kafkaBrokerEnabled()">kafka_topic</mat-option>
            </mat-select>
            @if (!kafkaBrokerEnabled()) {
              <mat-hint>{{ 'INTEGRATION.KAFKA_TRANSPORT_HINT' | translate }}</mat-hint>
            }
          </mat-form-field>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
            <mat-label>{{
              form.get('transport_type')?.value === 'kafka_topic'
                ? ('INTEGRATION.KAFKA_TOPIC' | translate)
                : ('INTEGRATION.ENDPOINT_URL' | translate)
            }}</mat-label>
            <input matInput formControlName="endpoint_url" />
          </mat-form-field>
          @if (form.get('transport_type')?.value === 'kafka_topic') {
            <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
              <mat-label>{{ 'INTEGRATION.KAFKA_PARTITION_KEY' | translate }}</mat-label>
              <input matInput formControlName="partition_key_path" placeholder="event.id" />
              <mat-hint>{{ 'INTEGRATION.KAFKA_PARTITION_KEY_HINT' | translate }}</mat-hint>
            </mat-form-field>
          }
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
            <mat-label>{{ 'INTEGRATION.MEDIA_DELIVERY_MODE' | translate }}</mat-label>
            <mat-select formControlName="media_delivery_mode">
              <mat-option value="url">url</mat-option>
              <mat-option
                value="http_multipart"
                [disabled]="form.get('transport_type')?.value !== 'http_webhook' || form.get('batch_enabled')?.value"
              >
                http_multipart
              </mat-option>
              <mat-option value="s3_presigned" [disabled]="!integrationS3MediaEnabled()">s3_presigned</mat-option>
            </mat-select>
            @if (form.get('media_delivery_mode')?.value === 'http_multipart') {
              <mat-hint>{{ 'INTEGRATION.MEDIA_MULTIPART_HINT' | translate }}</mat-hint>
            }
            @if (form.get('media_delivery_mode')?.value === 's3_presigned' && !integrationS3MediaEnabled()) {
              <mat-hint>{{ 'INTEGRATION.S3_MEDIA_HINT' | translate }}</mat-hint>
            }
          </mat-form-field>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          @if (form.get('transport_type')?.value !== 'kafka_topic') {
            <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
              <mat-label>{{ 'INTEGRATION.AUTH_TYPE' | translate }}</mat-label>
              <mat-select formControlName="auth_type">
                <mat-option value="none">none</mat-option>
                <mat-option value="bearer">bearer</mat-option>
                <mat-option value="basic">basic</mat-option>
                <mat-option value="hmac">hmac</mat-option>
              </mat-select>
            </mat-form-field>
          }
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
            <mat-label>{{ 'INTEGRATION.PAYLOAD_MODE' | translate }}</mat-label>
            <mat-select formControlName="payload_mode">
              <mat-option value="canonical_v1">canonical_v1</mat-option>
              <mat-option value="mapped_v1">mapped_v1</mat-option>
              <mat-option value="batch_array_v1">batch_array_v1</mat-option>
            </mat-select>
            <mat-hint>{{ 'INTEGRATION.PAYLOAD_MODE_HINT' | translate }}</mat-hint>
          </mat-form-field>
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
            <mat-label>{{ 'INTEGRATION.CONTRACT_VERSION' | translate }}</mat-label>
            <input matInput formControlName="contract_version" />
          </mat-form-field>
        </div>

        <div class="ivap-panel ivap-panel-body space-y-3">
          <div class="flex items-center justify-between gap-4 flex-wrap">
            <div>
              <div class="text-sm font-medium text-primary">{{ 'INTEGRATION.BATCH_TITLE' | translate }}</div>
              <p class="text-xs text-secondary m-0">{{ 'INTEGRATION.BATCH_HINT' | translate }}</p>
            </div>
            <mat-slide-toggle formControlName="batch_enabled">{{ 'INTEGRATION.BATCH_ENABLE' | translate }}</mat-slide-toggle>
          </div>
          @if (form.get('batch_enabled')?.value) {
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
              <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
                <mat-label>{{ 'INTEGRATION.BATCH_MAX_EVENTS' | translate }}</mat-label>
                <input matInput type="number" min="1" max="100" formControlName="batch_max_events" />
              </mat-form-field>
              <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
                <mat-label>{{ 'INTEGRATION.BATCH_FLUSH_SECONDS' | translate }}</mat-label>
                <input matInput type="number" min="1" max="300" formControlName="batch_flush_seconds" />
              </mat-form-field>
            </div>
          }
        </div>

        @if (form.get('transport_type')?.value !== 'kafka_topic') {
          <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
            <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
              <mat-label>{{ 'INTEGRATION.TOKEN' | translate }}</mat-label>
              <input matInput formControlName="token" />
            </mat-form-field>
            <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
              <mat-label>{{ 'INTEGRATION.USERNAME' | translate }}</mat-label>
              <input matInput formControlName="username" />
            </mat-form-field>
            <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
              <mat-label>{{ 'INTEGRATION.PASSWORD_OR_SECRET' | translate }}</mat-label>
              <input matInput formControlName="password_or_secret" />
            </mat-form-field>
          </div>
        }

        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
          <mat-label>{{ 'INTEGRATION.PIPELINES' | translate }}</mat-label>
          <mat-select formControlName="pipeline_ids" multiple>
            @for (p of pipelines(); track p.id) {
              <mat-option [value]="p.id">{{ p.camera_name || p.id }} — {{ p.model_name || '-' }}</mat-option>
            }
          </mat-select>
        </mat-form-field>

        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
          <mat-label>{{ 'INTEGRATION.EVENT_TYPES' | translate }}</mat-label>
          <input matInput formControlName="event_types" [placeholder]="'face_recognition, smoke_alarm'" />
        </mat-form-field>

        <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
          <mat-label>{{ 'INTEGRATION.SEVERITIES' | translate }}</mat-label>
          <input matInput formControlName="severities" [placeholder]="'high, critical'" />
        </mat-form-field>

        @if (form.get('transport_type')?.value !== 'kafka_topic') {
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
            <mat-label>{{ 'INTEGRATION.CUSTOM_HEADERS' | translate }}</mat-label>
            <textarea
              matInput
              rows="3"
              formControlName="custom_headers_json"
              [placeholder]="customHeadersPlaceholder"
            ></textarea>
            <mat-hint>{{ 'INTEGRATION.JSON_HINT' | translate }}</mat-hint>
          </mat-form-field>
        }

        @if (form.get('payload_mode')?.value === 'mapped_v1') {
          <div class="space-y-3 rounded-xl border border-border p-4 bg-[var(--bg-elevated)]">
            <div>
              <div class="text-sm font-medium text-primary">{{ 'INTEGRATION.FIELD_MAP_TITLE' | translate }}</div>
              <p class="text-xs text-secondary m-0 mt-1">{{ 'INTEGRATION.FIELD_MAP_HINT' | translate }}</p>
            </div>

            @for (group of fieldMapGroups(); track group.groupKey) {
              <div class="space-y-2">
                <div class="text-xs font-semibold uppercase tracking-wide text-muted">{{ group.groupKey | translate }}</div>
                <div class="rounded-lg border border-border overflow-hidden">
                  <table class="w-full text-sm">
                    <thead>
                      <tr class="border-b border-border">
                        <th class="text-left px-3 py-2 text-muted font-medium w-[42%]">
                          {{ 'INTEGRATION.FIELD_MAP_SOURCE' | translate }}
                        </th>
                        <th class="text-left px-3 py-2 text-muted font-medium">
                          {{ 'INTEGRATION.FIELD_MAP_TARGET' | translate }}
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      @for (field of group.fields; track field.path) {
                        <tr class="border-b border-border last:border-b-0 hover-row">
                          <td class="px-3 py-2 align-top">
                            <div class="font-medium text-primary">{{ field.labelKey | translate }}</div>
                            <code class="text-[11px] text-muted">{{ field.path }}</code>
                            @if (field.hintKey) {
                              <div class="text-[11px] text-secondary mt-1">{{ field.hintKey | translate }}</div>
                            }
                          </td>
                          <td class="px-3 py-2 align-top">
                            <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full !mb-0">
                              <input
                                matInput
                                [value]="mappingTarget(field.path)"
                                (input)="setMappingTarget(field.path, $any($event.target).value)"
                                [placeholder]="defaultTargetPlaceholder(field.path)"
                              />
                            </mat-form-field>
                          </td>
                        </tr>
                      }
                    </tbody>
                  </table>
                </div>
              </div>
            }
          </div>
        }

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4 ivap-panel ivap-panel-body">
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
            <mat-label>{{ 'INTEGRATION.COMPUTED_FIELDS' | translate }}</mat-label>
            <textarea
              matInput
              rows="4"
              formControlName="computed_fields_json"
              [placeholder]="computedFieldsPlaceholder"
            ></textarea>
            <mat-hint>{{ 'INTEGRATION.COMPUTED_HINT' | translate }}</mat-hint>
          </mat-form-field>
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
            <mat-label>{{ 'INTEGRATION.REDACT_PATHS' | translate }}</mat-label>
            <textarea
              matInput
              rows="4"
              formControlName="redact_paths"
              [placeholder]="redactPathsPlaceholder"
            ></textarea>
            <mat-hint>{{ 'INTEGRATION.REDACT_HINT' | translate }}</mat-hint>
          </mat-form-field>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
            <mat-label>{{ 'INTEGRATION.TIMEOUT_SECONDS' | translate }}</mat-label>
            <input matInput type="number" min="1" max="120" formControlName="timeout_seconds" />
          </mat-form-field>
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
            <mat-label>{{ 'INTEGRATION.MAX_ATTEMPTS' | translate }}</mat-label>
            <input matInput type="number" min="1" max="20" formControlName="max_attempts" />
          </mat-form-field>
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
            <mat-label>{{ 'INTEGRATION.BACKOFF_SECONDS' | translate }}</mat-label>
            <input matInput type="number" min="1" max="300" formControlName="backoff_seconds" />
          </mat-form-field>
          <mat-form-field ivapField="form" appearance="outline" subscriptSizing="dynamic" class="w-full">
            <mat-label>{{ 'INTEGRATION.RATE_LIMIT_RPS' | translate }}</mat-label>
            <input matInput type="number" min="1" max="1000" formControlName="rate_limit_rps" />
            <mat-hint>{{ 'INTEGRATION.RATE_LIMIT_HINT' | translate }}</mat-hint>
          </mat-form-field>
        </div>

        <div class="flex items-center justify-between gap-4 flex-wrap">
          <mat-slide-toggle formControlName="enabled">{{ 'COMMON.ACTIVE' | translate }}</mat-slide-toggle>
          <div class="flex gap-2 flex-wrap justify-end">
            @if (editingId()) {
              <button
                mat-stroked-button
                type="button"
                (click)="previewCurrent()"
                [disabled]="previewing()"
              >
                <mat-icon>visibility</mat-icon>
                {{ 'INTEGRATION.PREVIEW' | translate }}
              </button>
            }
            <button mat-stroked-button type="button" (click)="resetForm()">
              {{ 'COMMON.CANCEL' | translate }}
            </button>
            <button mat-flat-button color="primary" type="submit" [disabled]="saving()">
              <mat-icon>save</mat-icon>
              {{ 'COMMON.SAVE' | translate }}
            </button>
          </div>
        </div>
      </form>

      @if (previewResult()) {
        <div class="ivap-panel ivap-panel-body space-y-3">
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

      <div class="space-y-3 ivap-panel ivap-panel-body">
        <div class="flex items-center justify-between gap-4 flex-wrap">
          <div>
            <h4 class="text-sm font-semibold text-primary m-0">{{ 'INTEGRATION.LOGS_TITLE' | translate }}</h4>
            <p class="text-xs text-secondary m-0">{{ 'INTEGRATION.LOGS_SUBTITLE' | translate }}</p>
          </div>
          <div class="flex items-center gap-2">
            <button
              mat-stroked-button
              type="button"
              (click)="retryFilteredDeliveries()"
              [disabled]="loadingLogs() || !hasRetryableDeliveries()"
              [matTooltip]="hasRetryableDeliveries() ? ('INTEGRATION.RETRY_FILTERED' | translate) : ('INTEGRATION.RETRY_FILTERED_DISABLED' | translate)"
            >
              <mat-icon>replay</mat-icon>
              {{ 'INTEGRATION.RETRY_FILTERED' | translate }}
            </button>
            <button mat-stroked-button type="button" (click)="loadDeliveries()">
              <mat-icon>refresh</mat-icon>
              {{ 'COMMON.REFRESH' | translate }}
            </button>
          </div>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-3 gap-3 ivap-filter-toolbar">
          <mat-form-field ivapField="toolbar" appearance="outline" subscriptSizing="dynamic" class="w-full">
            <mat-label>{{ 'INTEGRATION.LOGS_DESTINATION' | translate }}</mat-label>
            <mat-select [value]="selectedLogIntegrationId()" (valueChange)="onLogIntegrationChange($event)">
              <mat-option value="">{{ 'INTEGRATION.ALL_DESTINATIONS' | translate }}</mat-option>
              @for (i of integrations(); track i.id) {
                <mat-option [value]="i.id">{{ i.name }}</mat-option>
              }
            </mat-select>
          </mat-form-field>
          <mat-form-field ivapField="toolbar" appearance="outline" subscriptSizing="dynamic" class="w-full">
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

        <div class="rounded-xl overflow-hidden ivap-panel">
          @if (loadingLogs()) {
            <mat-progress-bar mode="indeterminate" />
          }
          <table mat-table [dataSource]="deliveries()" class="w-full">
            <ng-container matColumnDef="endpoint">
              <th mat-header-cell *matHeaderCellDef>{{ 'INTEGRATION.COL_DESTINATION' | translate }}</th>
              <td mat-cell *matCellDef="let row" class="text-xs">{{ endpointName(row.integration_endpoint_id) }}</td>
            </ng-container>
            <ng-container matColumnDef="status">
              <th mat-header-cell *matHeaderCellDef>{{ 'COMMON.STATUS' | translate }}</th>
              <td mat-cell *matCellDef="let row" class="text-xs">{{ row.status }}</td>
            </ng-container>
            <ng-container matColumnDef="attempt">
              <th mat-header-cell *matHeaderCellDef>{{ 'INTEGRATION.COL_ATTEMPT' | translate }}</th>
              <td mat-cell *matCellDef="let row" class="text-xs">{{ row.attempt_count }}</td>
            </ng-container>
            <ng-container matColumnDef="response">
              <th mat-header-cell *matHeaderCellDef>{{ 'INTEGRATION.COL_RESPONSE' | translate }}</th>
              <td mat-cell *matCellDef="let row" class="text-xs">
                @if (row.response_status != null) {
                  {{ row.response_status }}
                } @else {
                  —
                }
              </td>
            </ng-container>
            <ng-container matColumnDef="created_at">
              <th mat-header-cell *matHeaderCellDef>{{ 'INTEGRATION.COL_CREATED_AT' | translate }}</th>
              <td mat-cell *matCellDef="let row" class="text-xs whitespace-nowrap">{{ row.created_at | date:'short' }}</td>
            </ng-container>
            <ng-container matColumnDef="detail">
              <th mat-header-cell *matHeaderCellDef>{{ 'INTEGRATION.COL_DETAIL' | translate }}</th>
              <td mat-cell *matCellDef="let row" class="text-xs truncate max-w-xs">
                {{ row.error_detail || row.response_body_snippet || '—' }}
              </td>
            </ng-container>
            <ng-container matColumnDef="actions">
              <th mat-header-cell *matHeaderCellDef class="text-right">{{ 'COMMON.ACTIONS' | translate }}</th>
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
  templates = signal<IntegrationTemplateResponse[]>([]);
  selectedTemplate = signal('');
  filterIdentity = signal('');
  filterMinBoxCount = signal<number | null>(null);
  blacklistPersonIds = signal('');
  pipelines = signal<PipelineResponse[]>([]);
  deliveries = signal<IntegrationDeliveryResponse[]>([]);
  editingId = signal<string | null>(null);
  dataIntegrationEnabled = signal(true);
  saving = signal(false);
  previewing = signal(false);
  previewResult = signal<{ canonical_json: string; outbound_json: string } | null>(null);
  readonly canonicalFields = INTEGRATION_CANONICAL_FIELDS;
  readonly customHeadersPlaceholder = '{"X-Source": "ivap"}';
  readonly computedFieldsPlaceholder =
    '{"generatedAt":{"op":"now_iso"},"eventKey":{"concat":[{"from":"event.type"},{"const":":"},{"from":"event.id"}]}}';
  readonly redactPathsPlaceholder = 'payload.detections';
  kafkaBrokerEnabled = signal(false);
  integrationS3MediaEnabled = signal(false);
  mappingTargets = signal<Record<string, string>>({});
  fieldMapGroups = computed(() => {
    const byGroup = new Map<string, IntegrationCanonicalField[]>();
    for (const field of this.canonicalFields) {
      const list = byGroup.get(field.groupKey) ?? [];
      list.push(field);
      byGroup.set(field.groupKey, list);
    }
    return Array.from(byGroup.entries()).map(([groupKey, fields]) => ({ groupKey, fields }));
  });
  loadingLogs = signal(false);
  selectedLogIntegrationId = signal('');
  selectedLogStatus = signal('');

  form = this.fb.group({
    name: [''],
    transport_type: ['http_webhook'],
    media_delivery_mode: ['url'],
    endpoint_url: [''],
    partition_key_path: [''],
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
    rate_limit_rps: ['' as string | number],
    contract_version: ['1'],
    batch_enabled: [false],
    batch_max_events: [10],
    batch_flush_seconds: [5],
    computed_fields_json: [''],
    redact_paths: [''],
    custom_headers_json: [''],
    enabled: [true],
  });
  deliveryColumns = ['endpoint', 'status', 'attempt', 'response', 'created_at', 'detail', 'actions'];

  ngOnInit(): void {
    this.systemFeatures.ensureLoaded();
    this.systemFeatures.refresh().subscribe(() => {
      this.dataIntegrationEnabled.set(this.systemFeatures.dataIntegration());
      this.kafkaBrokerEnabled.set(this.systemFeatures.features().kafka_broker);
      this.integrationS3MediaEnabled.set(this.systemFeatures.features().integration_s3_media);
      if (this.dataIntegrationEnabled()) {
        this.loadAll();
      }
    });
  }

  private toastApiError(err: unknown): void {
    this.toastr.error(
      formatApiError(err, this.translate.instant('TOAST.ERROR')),
      this.translate.instant('TOAST.ERROR'),
    );
  }

  loadAll(): void {
    if (!this.dataIntegrationEnabled()) return;
    this.enterprise.listIntegrations(true).subscribe({
      next: (rows) => {
        this.integrations.set(rows);
        this.loadDeliveries();
      },
      error: (err) => this.toastApiError(err),
    });
    this.enterprise.listIntegrationTemplates().subscribe({
      next: (rows) => this.templates.set(rows),
      error: () => this.templates.set([]),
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
        error: (err) => this.toastApiError(err),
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
    this.selectedTemplate.set('');
    this.filterIdentity.set(typeof eventFilter['identity'] === 'string' ? String(eventFilter['identity']) : '');
    this.filterMinBoxCount.set(
      typeof eventFilter['min_box_count'] === 'number' ? eventFilter['min_box_count'] : null,
    );
    this.blacklistPersonIds.set(
      Array.isArray(eventFilter['person_ids']) ? (eventFilter['person_ids'] as string[]).join(', ') : '',
    );
    this.form.patchValue({
      name: row.name,
      transport_type: row.transport_type || 'http_webhook',
      media_delivery_mode: row.media_delivery_mode || 'url',
      endpoint_url: row.endpoint_url,
      partition_key_path: this.partitionKeyFromConfig(row.transport_config),
      auth_type: row.auth_type,
      payload_mode: row.payload_mode,
      pipeline_ids: pipelineIds,
      event_types: eventTypes,
      severities,
      timeout_seconds: row.timeout_seconds ?? 10,
      max_attempts: row.max_attempts ?? 5,
      backoff_seconds: row.backoff_seconds ?? 2,
      rate_limit_rps: row.rate_limit_rps ?? '',
      contract_version: row.contract_version ?? '1',
      batch_enabled: !!row.batch_enabled,
      batch_max_events: row.batch_max_events ?? 10,
      batch_flush_seconds: row.batch_flush_seconds ?? 5,
      enabled: row.enabled,
      token: '',
      username: '',
      password_or_secret: '',
      custom_headers_json: this.stringifyJson(row.custom_headers),
    });
    this.loadMappingTargetsFromProfile(row.mapping_profile);
    this.loadAdvancedMappingFromProfile(row.mapping_profile);
  }

  resetForm(): void {
    this.form.reset({
      name: '',
      transport_type: 'http_webhook',
      media_delivery_mode: 'url',
      endpoint_url: '',
      partition_key_path: '',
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
      rate_limit_rps: '',
      contract_version: '1',
      batch_enabled: false,
      batch_max_events: 10,
      batch_flush_seconds: 5,
      computed_fields_json: '',
      redact_paths: '',
      custom_headers_json: '',
      enabled: true,
    });
    this.mappingTargets.set({});
    this.previewResult.set(null);
    this.selectedTemplate.set('');
    this.filterIdentity.set('');
    this.filterMinBoxCount.set(null);
    this.blacklistPersonIds.set('');
  }

  save(): void {
    const raw = this.form.getRawValue();
    const transportType = String(raw.transport_type || 'http_webhook');
    const mediaMode = String(raw.media_delivery_mode || 'url');
    if (transportType === 'kafka_topic' && !this.kafkaBrokerEnabled()) {
      this.toastr.warning(this.translate.instant('INTEGRATION.KAFKA_TRANSPORT_HINT'));
      return;
    }
    if (mediaMode === 's3_presigned' && !this.integrationS3MediaEnabled()) {
      this.toastr.warning(this.translate.instant('INTEGRATION.S3_MEDIA_HINT'));
      return;
    }
    if (mediaMode === 'http_multipart') {
      if (transportType !== 'http_webhook') {
        this.toastr.warning(this.translate.instant('INTEGRATION.MEDIA_MULTIPART_TRANSPORT_HINT'));
        return;
      }
      if (raw.batch_enabled) {
        this.toastr.warning(this.translate.instant('INTEGRATION.MEDIA_MULTIPART_BATCH_HINT'));
        return;
      }
    }
    const authType = transportType === 'kafka_topic' ? 'none' : raw.auth_type || 'none';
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
    const identity = this.filterIdentity().trim();
    if (identity === 'known' || identity === 'unknown') {
      eventFilter['identity'] = identity;
    }
    const personIds = this.blacklistPersonIds()
      .split(/[,;\s]+/)
      .map((v) => v.trim())
      .filter(Boolean);
    if (personIds.length) {
      eventFilter['person_ids'] = personIds;
    }
    if (this.filterMinBoxCount() != null) {
      eventFilter['min_box_count'] = this.filterMinBoxCount();
    }

    let customHeaders: Record<string, unknown> | null = null;
    if (transportType !== 'kafka_topic') {
      try {
        customHeaders = this.parseJsonObject(raw.custom_headers_json, 'INTEGRATION.INVALID_CUSTOM_HEADERS');
      } catch {
        return;
      }
    }

    const payloadMode = String(raw.payload_mode || 'canonical_v1');
    let mappingProfile: Record<string, unknown> | null;
    try {
      mappingProfile = this.buildMappingProfile(payloadMode, raw);
    } catch {
      return;
    }

    const payload: IntegrationEndpointUpsert = {
      name: String(raw.name || '').trim(),
      endpoint_url: String(raw.endpoint_url || '').trim(),
      enabled: !!raw.enabled,
      auth_type: authType,
      payload_mode: payloadMode,
      event_filter: Object.keys(eventFilter).length ? eventFilter : null,
      auth_config: this.buildAuthConfig(authType, raw),
      custom_headers: customHeaders,
      mapping_profile: mappingProfile,
      timeout_seconds: Math.min(120, Math.max(1, Number(raw.timeout_seconds) || 10)),
      max_attempts: Math.min(20, Math.max(1, Number(raw.max_attempts) || 5)),
      backoff_seconds: Math.min(300, Math.max(1, Number(raw.backoff_seconds) || 2)),
      rate_limit_rps: this.parseOptionalRateLimit(raw.rate_limit_rps),
      contract_version: String(raw.contract_version || '1').trim() || '1',
      batch_enabled: !!raw.batch_enabled,
      batch_max_events: Math.min(100, Math.max(1, Number(raw.batch_max_events) || 10)),
      batch_flush_seconds: Math.min(300, Math.max(1, Number(raw.batch_flush_seconds) || 5)),
      transport_type: transportType,
      transport_config: this.buildTransportConfig(raw),
      media_delivery_mode: mediaMode,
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
      error: (err) => this.toastApiError(err),
    });
  }

  remove(row: IntegrationEndpointResponse): void {
    this.enterprise.deleteIntegration(row.id).subscribe({
      next: () => {
        this.toastr.success(this.translate.instant('INTEGRATION.DELETED'));
        this.loadAll();
      },
      error: (err) => this.toastApiError(err),
    });
  }

  previewRow(row: IntegrationEndpointResponse): void {
    this.previewing.set(true);
    this.enterprise
      .previewIntegration(row.id)
      .pipe(finalize(() => this.previewing.set(false)))
      .subscribe({
        next: (res) => this.showPreview(res.canonical_payload, res.outbound_payload),
        error: (err) => this.toastApiError(err),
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
      error: (err) => this.toastApiError(err),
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
      error: (err) => this.toastApiError(err),
    });
  }

  retryFilteredDeliveries(): void {
    this.dialog
      .open(ConfirmDialogComponent, {
        ...APP_M3_DIALOG_DEFAULTS,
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
            error: (err) => this.toastApiError(err),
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

  templateLabel(code: string): string {
    const key = `INTEGRATION.TEMPLATE_${code.toUpperCase()}`;
    const translated = this.translate.instant(key);
    return translated === key ? code : translated;
  }

  showBlacklistIds(): boolean {
    return this.selectedTemplate() === 'blacklist' || this.filterIdentity() === 'unknown';
  }

  applyTemplate(code: string): void {
    const selected = String(code || '');
    this.selectedTemplate.set(selected);
    if (!selected) {
      return;
    }
    const template = this.templates().find((row) => row.code === selected);
    if (!template) {
      return;
    }
    const filter = template.event_filter ?? {};
    const eventTypes = Array.isArray(filter['event_types']) ? (filter['event_types'] as string[]).join(', ') : '';
    this.filterIdentity.set(typeof filter['identity'] === 'string' ? String(filter['identity']) : '');
    this.filterMinBoxCount.set(typeof filter['min_box_count'] === 'number' ? filter['min_box_count'] : null);
    if (selected !== 'blacklist') {
      this.blacklistPersonIds.set('');
    }
    this.form.patchValue({
      name: this.templateLabel(template.code),
      payload_mode: template.payload_mode || 'mapped_v1',
      event_types: eventTypes,
    });
    this.loadMappingTargetsFromProfile(template.mapping_profile);
  }

  mappingTarget(sourcePath: string): string {
    return this.mappingTargets()[sourcePath] ?? '';
  }

  setMappingTarget(sourcePath: string, targetField: string): void {
    this.mappingTargets.update((current) => ({
      ...current,
      [sourcePath]: targetField,
    }));
  }

  defaultTargetPlaceholder(sourcePath: string): string {
    const leaf = sourcePath.includes('.') ? sourcePath.split('.').pop()! : sourcePath;
    return leaf.replace(/_url$/, 'Url');
  }

  private loadMappingTargetsFromProfile(
    profile: Record<string, unknown> | null | undefined,
  ): void {
    const targets: Record<string, string> = {};
    const fieldMap = profile?.['field_map'];
    if (fieldMap && typeof fieldMap === 'object' && !Array.isArray(fieldMap)) {
      for (const [targetField, sourceSpec] of Object.entries(fieldMap as Record<string, unknown>)) {
        if (typeof sourceSpec === 'string') {
          targets[sourceSpec] = targetField;
        }
      }
    }
    this.mappingTargets.set(targets);
  }

  private buildMappingProfile(
    payloadMode: string,
    raw: ReturnType<typeof this.form.getRawValue>,
  ): Record<string, unknown> | null {
    const profile: Record<string, unknown> = {};
    if (payloadMode === 'mapped_v1') {
      const fieldMap = this.buildFieldMapFromTargets();
      if (Object.keys(fieldMap).length) {
        profile['field_map'] = fieldMap;
      }
    }
    try {
      const computed = this.parseJsonObject(raw.computed_fields_json, 'INTEGRATION.INVALID_COMPUTED');
      if (computed && Object.keys(computed).length) {
        profile['computed_fields'] = computed;
      }
    } catch {
      throw new Error('invalid computed');
    }
    const redactPaths = String(raw.redact_paths || '')
      .split(/[\n,;]+/)
      .map((v) => v.trim())
      .filter(Boolean);
    if (redactPaths.length) {
      profile['redact_paths'] = redactPaths;
    }
    return Object.keys(profile).length ? profile : null;
  }

  private buildFieldMapFromTargets(): Record<string, string> {
    const fieldMap: Record<string, string> = {};
    for (const [sourcePath, targetField] of Object.entries(this.mappingTargets())) {
      const target = targetField.trim();
      if (target) {
        fieldMap[target] = sourcePath;
      }
    }
    return fieldMap;
  }

  private loadAdvancedMappingFromProfile(
    profile: Record<string, unknown> | null | undefined,
  ): void {
    const computed = profile?.['computed_fields'];
    const redact = profile?.['redact_paths'];
    this.form.patchValue({
      computed_fields_json:
        computed && typeof computed === 'object' && !Array.isArray(computed)
          ? JSON.stringify(computed, null, 2)
          : '',
      redact_paths: Array.isArray(redact) ? (redact as string[]).join('\n') : '',
    });
  }

  private buildMappingProfileFromTargets(): Record<string, unknown> | null {
    const fieldMap = this.buildFieldMapFromTargets();
    return Object.keys(fieldMap).length ? { field_map: fieldMap } : null;
  }

  private parseOptionalRateLimit(raw: string | number | null | undefined): number | null {
    const text = String(raw ?? '').trim();
    if (!text) return null;
    const value = Math.min(1000, Math.max(1, Number(text)));
    return Number.isFinite(value) ? value : null;
  }

  private partitionKeyFromConfig(config: Record<string, unknown> | null | undefined): string {
    const path = config?.['partition_key_path'];
    return typeof path === 'string' ? path : '';
  }

  private buildTransportConfig(raw: {
    transport_type?: string | null;
    partition_key_path?: string | null;
  }): Record<string, unknown> | null {
    if (String(raw.transport_type || 'http_webhook') !== 'kafka_topic') {
      return null;
    }
    const path = String(raw.partition_key_path || '').trim();
    return path ? { partition_key_path: path } : null;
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
