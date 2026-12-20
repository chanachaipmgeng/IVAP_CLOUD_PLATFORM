/** Canonical source paths from ``integration_service.build_canonical_payload`` (mapped_v1). */

export interface IntegrationCanonicalField {
  path: string;
  labelKey: string;
  groupKey: string;
  hintKey?: string;
}

export const INTEGRATION_CANONICAL_FIELD_GROUPS = [
  'INTEGRATION.FIELD_GROUP_EVENT',
  'INTEGRATION.FIELD_GROUP_CONTEXT',
  'INTEGRATION.FIELD_GROUP_MEDIA',
  'INTEGRATION.FIELD_GROUP_FACTS',
  'INTEGRATION.FIELD_GROUP_PAYLOAD',
] as const;

export const INTEGRATION_CANONICAL_FIELDS: IntegrationCanonicalField[] = [
  { path: 'event.id', labelKey: 'INTEGRATION.FIELD_EVENT_ID', groupKey: 'INTEGRATION.FIELD_GROUP_EVENT' },
  { path: 'event.type', labelKey: 'INTEGRATION.FIELD_EVENT_TYPE', groupKey: 'INTEGRATION.FIELD_GROUP_EVENT' },
  { path: 'event.status', labelKey: 'INTEGRATION.FIELD_EVENT_STATUS', groupKey: 'INTEGRATION.FIELD_GROUP_EVENT' },
  { path: 'event.severity', labelKey: 'INTEGRATION.FIELD_EVENT_SEVERITY', groupKey: 'INTEGRATION.FIELD_GROUP_EVENT' },
  { path: 'event.confidence', labelKey: 'INTEGRATION.FIELD_EVENT_CONFIDENCE', groupKey: 'INTEGRATION.FIELD_GROUP_EVENT' },
  { path: 'event.occurred_at', labelKey: 'INTEGRATION.FIELD_EVENT_OCCURRED_AT', groupKey: 'INTEGRATION.FIELD_GROUP_EVENT' },
  { path: 'event.dedup_key', labelKey: 'INTEGRATION.FIELD_EVENT_DEDUP_KEY', groupKey: 'INTEGRATION.FIELD_GROUP_EVENT' },
  {
    path: 'context.company_id',
    labelKey: 'INTEGRATION.FIELD_COMPANY_ID',
    groupKey: 'INTEGRATION.FIELD_GROUP_CONTEXT',
  },
  {
    path: 'context.pipeline_id',
    labelKey: 'INTEGRATION.FIELD_PIPELINE_ID',
    groupKey: 'INTEGRATION.FIELD_GROUP_CONTEXT',
  },
  {
    path: 'context.camera_id',
    labelKey: 'INTEGRATION.FIELD_CAMERA_ID',
    groupKey: 'INTEGRATION.FIELD_GROUP_CONTEXT',
  },
  {
    path: 'media.snapshot_url',
    labelKey: 'INTEGRATION.FIELD_SNAPSHOT_URL',
    groupKey: 'INTEGRATION.FIELD_GROUP_MEDIA',
    hintKey: 'INTEGRATION.FIELD_SNAPSHOT_HINT',
  },
  {
    path: 'media.clip_url',
    labelKey: 'INTEGRATION.FIELD_CLIP_URL',
    groupKey: 'INTEGRATION.FIELD_GROUP_MEDIA',
    hintKey: 'INTEGRATION.FIELD_CLIP_HINT',
  },
  { path: 'facts.person_id', labelKey: 'INTEGRATION.FIELD_PERSON_ID', groupKey: 'INTEGRATION.FIELD_GROUP_FACTS' },
  { path: 'facts.person_name', labelKey: 'INTEGRATION.FIELD_PERSON_NAME', groupKey: 'INTEGRATION.FIELD_GROUP_FACTS' },
  { path: 'facts.known', labelKey: 'INTEGRATION.FIELD_KNOWN', groupKey: 'INTEGRATION.FIELD_GROUP_FACTS' },
  { path: 'facts.reason', labelKey: 'INTEGRATION.FIELD_REASON', groupKey: 'INTEGRATION.FIELD_GROUP_FACTS' },
  { path: 'facts.plate', labelKey: 'INTEGRATION.FIELD_PLATE', groupKey: 'INTEGRATION.FIELD_GROUP_FACTS' },
  { path: 'facts.count_in', labelKey: 'INTEGRATION.FIELD_COUNT_IN', groupKey: 'INTEGRATION.FIELD_GROUP_FACTS' },
  { path: 'facts.count_out', labelKey: 'INTEGRATION.FIELD_COUNT_OUT', groupKey: 'INTEGRATION.FIELD_GROUP_FACTS' },
  { path: 'facts.count_total', labelKey: 'INTEGRATION.FIELD_COUNT_TOTAL', groupKey: 'INTEGRATION.FIELD_GROUP_FACTS' },
  { path: 'facts.box_count', labelKey: 'INTEGRATION.FIELD_BOX_COUNT', groupKey: 'INTEGRATION.FIELD_GROUP_FACTS' },
  { path: 'facts.labels', labelKey: 'INTEGRATION.FIELD_LABELS', groupKey: 'INTEGRATION.FIELD_GROUP_FACTS' },
  {
    path: 'payload',
    labelKey: 'INTEGRATION.FIELD_PAYLOAD',
    groupKey: 'INTEGRATION.FIELD_GROUP_PAYLOAD',
    hintKey: 'INTEGRATION.FIELD_PAYLOAD_HINT',
  },
];
