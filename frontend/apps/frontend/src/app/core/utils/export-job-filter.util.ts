/** Event statuses accepted by ``POST /enterprise/export-jobs`` filter (events + gdpr_full). */
export const EXPORT_EVENT_STATUS_OPTIONS = ['pending', 'handled', 'dismissed'] as const;

export type ExportEventStatusFilter = (typeof EXPORT_EVENT_STATUS_OPTIONS)[number] | '';

export function exportTypeSupportsEventFilter(exportType: string): boolean {
  const t = exportType.trim().toLowerCase();
  return t === 'events' || t === 'gdpr_full' || t === 'gdpr';
}

/** Build API ``filter`` payload; omit when empty so backend exports all rows. */
export function buildDataExportFilter(
  exportType: string,
  filterStatus: string,
): Record<string, unknown> | null {
  if (!exportTypeSupportsEventFilter(exportType)) {
    return null;
  }
  const status = filterStatus.trim();
  if (!status) {
    return null;
  }
  return { status };
}

export function formatExportFilterSummary(
  filter: Record<string, unknown> | null | undefined,
): string | null {
  if (!filter || typeof filter !== 'object') {
    return null;
  }
  const status = filter['status'];
  if (typeof status === 'string' && status.trim()) {
    return status.trim();
  }
  const keys = Object.keys(filter);
  if (!keys.length) {
    return null;
  }
  return JSON.stringify(filter);
}
