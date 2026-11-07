import { Directive, OnInit, computed, inject, signal } from '@angular/core';
import { FormBuilder } from '@angular/forms';
import { MatDialog } from '@angular/material/dialog';
import { ToastrService } from 'ngx-toastr';
import { TranslateService } from '@ngx-translate/core';
import { finalize } from 'rxjs';

import {
  IntegrationDeliveryResponse,
  IntegrationEndpointResponse,
  IntegrationEndpointUpsert,
  PipelineResponse,
} from '@app/core/models';
import { EnterpriseService } from '@app/core/services/enterprise.service';
import { PipelineService } from '@app/core/services/pipeline.service';
import { SystemFeaturesService } from '@app/core/services/system-features.service';
import { APP_M3_DIALOG_DEFAULTS } from '@app/core/dialog/app-dialog-defaults';
import { ConfirmDialogComponent } from '@app/shared/components/confirm-dialog/confirm-dialog.component';
import { formatApiError } from '@app/core/utils/format-api-error';
import {
  INTEGRATION_CANONICAL_FIELDS,
} from '@app/core/constants/integration-canonical-fields';
import {
  deliveryCanRetry,
  groupCanonicalFields,
  integrationBuildAuthConfig,
  integrationBuildTransportConfig,
  integrationDefaultTargetPlaceholder,
  integrationParseOptionalRateLimit,
  integrationPartitionKeyFromConfig,
  integrationStringifyJson,
} from './integration-routing-panel.helpers';

@Directive()
export class IntegrationRoutingPanelFacade implements OnInit {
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
  readonly canonicalFields = INTEGRATION_CANONICAL_FIELDS;
  readonly customHeadersPlaceholder = '{"X-Source": "ivap"}';
  readonly computedFieldsPlaceholder =
    '{"generatedAt":{"op":"now_iso"},"eventKey":{"concat":[{"from":"event.type"},{"const":":"},{"from":"event.id"}]}}';
  readonly redactPathsPlaceholder = 'payload.detections';
  kafkaBrokerEnabled = signal(false);
  integrationS3MediaEnabled = signal(false);
  mappingTargets = signal<Record<string, string>>({});
  fieldMapGroups = computed(() => groupCanonicalFields(this.canonicalFields));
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
    return deliveryCanRetry(row);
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
    return integrationDefaultTargetPlaceholder(sourcePath);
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
    return integrationParseOptionalRateLimit(raw);
  }

  private partitionKeyFromConfig(config: Record<string, unknown> | null | undefined): string {
    return integrationPartitionKeyFromConfig(config);
  }

  private buildTransportConfig(raw: {
    transport_type?: string | null;
    partition_key_path?: string | null;
  }): Record<string, unknown> | null {
    return integrationBuildTransportConfig(raw);
  }

  private stringifyJson(value: Record<string, unknown> | null | undefined): string {
    return integrationStringifyJson(value);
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
    return integrationBuildAuthConfig(authType, raw);
  }
}
