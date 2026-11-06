import {
  buildDataExportFilter,
  exportTypeSupportsEventFilter,
  formatExportFilterSummary,
} from './export-job-filter.util';

describe('export-job-filter.util', () => {
  it('supports event filter types and builds payload', () => {
    expect(exportTypeSupportsEventFilter('events')).toBe(true);
    expect(exportTypeSupportsEventFilter('cameras')).toBe(false);
    expect(buildDataExportFilter('events', '')).toBeNull();
    expect(buildDataExportFilter('events', 'pending')).toEqual({ status: 'pending' });
    expect(buildDataExportFilter('cameras', 'pending')).toBeNull();
  });

  it('formats filter summary', () => {
    expect(formatExportFilterSummary(null)).toBeNull();
    expect(formatExportFilterSummary({ status: ' handled ' })).toBe('handled');
    expect(formatExportFilterSummary({ other: 1 })).toBe('{"other":1}');
    expect(formatExportFilterSummary({})).toBeNull();
  });
});
