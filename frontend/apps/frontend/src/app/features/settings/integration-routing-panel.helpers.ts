import {
  IntegrationDeliveryResponse,
} from '@app/core/models';
import {
  INTEGRATION_CANONICAL_FIELDS,
  IntegrationCanonicalField,
} from '@app/core/constants/integration-canonical-fields';

export function groupCanonicalFields(
  fields: readonly IntegrationCanonicalField[] = INTEGRATION_CANONICAL_FIELDS,
): { groupKey: string; fields: IntegrationCanonicalField[] }[] {
  const byGroup = new Map<string, IntegrationCanonicalField[]>();
  for (const field of fields) {
    const list = byGroup.get(field.groupKey) ?? [];
    list.push(field);
    byGroup.set(field.groupKey, list);
  }
  return Array.from(byGroup.entries()).map(([groupKey, groupFields]) => ({
    groupKey,
    fields: groupFields,
  }));
}

export function deliveryCanRetry(row: IntegrationDeliveryResponse): boolean {
  const status = String(row.status || '').toLowerCase();
  return status === 'failed' || status === 'dead_letter';
}

export function integrationDefaultTargetPlaceholder(sourcePath: string): string {
  const leaf = sourcePath.includes('.') ? sourcePath.split('.').pop()! : sourcePath;
  return leaf.replace(/_url$/, 'Url');
}

export function integrationParseOptionalRateLimit(
  raw: string | number | null | undefined,
): number | null {
  const text = String(raw ?? '').trim();
  if (!text) return null;
  const value = Math.min(1000, Math.max(1, Number(text)));
  return Number.isFinite(value) ? value : null;
}

export function integrationPartitionKeyFromConfig(
  config: Record<string, unknown> | null | undefined,
): string {
  const path = config?.['partition_key_path'];
  return typeof path === 'string' ? path : '';
}

export function integrationBuildTransportConfig(raw: {
  transport_type?: string | null;
  partition_key_path?: string | null;
}): Record<string, unknown> | null {
  if (String(raw.transport_type || 'http_webhook') !== 'kafka_topic') {
    return null;
  }
  const path = String(raw.partition_key_path || '').trim();
  return path ? { partition_key_path: path } : null;
}

export function integrationStringifyJson(
  value: Record<string, unknown> | null | undefined,
): string {
  if (!value || !Object.keys(value).length) return '';
  return JSON.stringify(value, null, 2);
}

export function integrationBuildAuthConfig(
  authType: string,
  raw: {
    token?: string | null;
    username?: string | null;
    password_or_secret?: string | null;
  },
): Record<string, unknown> | null {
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
