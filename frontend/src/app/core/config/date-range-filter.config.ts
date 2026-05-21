import { DateRangePreset } from '../utils/date-range';

/** Shared visibility + default for `app-date-range-filter` across pages and dialogs. */
export interface DateRangeFilterProfile {
  showAllPreset: boolean;
  show24hPreset: boolean;
  show90Preset: boolean;
  showThisMonthPreset: boolean;
  showLastMonthPreset: boolean;
  defaultPreset: DateRangePreset;
}

/** Full preset bar (Events, Analytics, Playback, bulk-delete dialog). */
export const STANDARD_DATE_RANGE_PROFILE: DateRangeFilterProfile = {
  showAllPreset: true,
  show24hPreset: true,
  show90Preset: true,
  showThisMonthPreset: true,
  showLastMonthPreset: true,
  defaultPreset: 'all',
};

export const EVENTS_DATE_RANGE_PROFILE: DateRangeFilterProfile = {
  ...STANDARD_DATE_RANGE_PROFILE,
  defaultPreset: 'all',
};

export const ANALYTICS_DATE_RANGE_PROFILE: DateRangeFilterProfile = {
  ...STANDARD_DATE_RANGE_PROFILE,
  defaultPreset: '30',
};

export const PLAYBACK_DATE_RANGE_PROFILE: DateRangeFilterProfile = {
  ...STANDARD_DATE_RANGE_PROFILE,
  defaultPreset: '30',
};

/** Bulk delete by range: same presets; default follows the list filter when provided. */
export const EVENT_DELETE_RANGE_PROFILE: DateRangeFilterProfile = {
  ...STANDARD_DATE_RANGE_PROFILE,
  defaultPreset: '30',
};
