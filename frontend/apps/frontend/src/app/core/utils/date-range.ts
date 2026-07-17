/** Shared date-range presets for Events, Playback, Analytics filters. */

export type DateRangePreset =
  | 'all'
  | '24h'
  | '7'
  | '30'
  | '90'
  | 'this_month'
  | 'last_month'
  | 'custom';

export interface DateRangeBounds {
  /** Inclusive start (local start of day for calendar presets). */
  start: Date;
  /** Exclusive end (start of next day after last included day). */
  end: Date;
}

export interface DateRangeQueryIso {
  start_date: string;
  end_date: string;
}

export function startOfDay(d: Date): Date {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate(), 0, 0, 0, 0);
}

/** Start of the day after `d` (exclusive upper bound for API `end_date` with `<=`). */
export function endOfDayExclusive(d: Date): Date {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1, 0, 0, 0, 0);
}

export function addDays(d: Date, days: number): Date {
  const x = new Date(d);
  x.setDate(x.getDate() + days);
  return x;
}

/** Last calendar day included in bounds (for mat-date-range end input). */
export function inclusiveEndDate(bounds: DateRangeBounds): Date {
  return addDays(bounds.end, -1);
}

export function resolvePresetBounds(
  preset: DateRangePreset,
  today: Date = new Date(),
): DateRangeBounds | null {
  if (preset === 'all') return null;
  if (preset === '24h') {
    return {
      start: new Date(today.getTime() - 24 * 60 * 60 * 1000),
      end: endOfDayExclusive(today),
    };
  }
  if (preset === '7') {
    return { start: startOfDay(addDays(today, -6)), end: endOfDayExclusive(today) };
  }
  if (preset === '30') {
    return { start: startOfDay(addDays(today, -29)), end: endOfDayExclusive(today) };
  }
  if (preset === '90') {
    return { start: startOfDay(addDays(today, -89)), end: endOfDayExclusive(today) };
  }
  if (preset === 'this_month') {
    return {
      start: startOfDay(new Date(today.getFullYear(), today.getMonth(), 1)),
      end: endOfDayExclusive(today),
    };
  }
  if (preset === 'last_month') {
    const first = new Date(today.getFullYear(), today.getMonth() - 1, 1);
    const last = new Date(today.getFullYear(), today.getMonth(), 0);
    return { start: startOfDay(first), end: endOfDayExclusive(last) };
  }
  return null;
}

export function boundsFromCustomRange(start: Date, end: Date): DateRangeBounds | null {
  const s = startOfDay(start);
  const e = startOfDay(end);
  if (e.getTime() < s.getTime()) return null;
  return { start: s, end: endOfDayExclusive(e) };
}

export function boundsToIsoQuery(bounds: DateRangeBounds): DateRangeQueryIso {
  return {
    start_date: bounds.start.toISOString(),
    end_date: bounds.end.toISOString(),
  };
}

function sameInstant(a: Date, b: Date, slackMs = 60_000): boolean {
  return Math.abs(a.getTime() - b.getTime()) <= slackMs;
}

/** Guess preset from URL ISO bounds (for restoring UI after refresh). */
export function inferPresetFromBounds(bounds: DateRangeBounds): DateRangePreset {
  const presets: DateRangePreset[] = ['24h', '7', '30', '90', 'this_month', 'last_month'];
  for (const p of presets) {
    const ref = resolvePresetBounds(p);
    if (ref && sameInstant(ref.start, bounds.start) && sameInstant(ref.end, bounds.end)) {
      return p;
    }
  }
  return 'custom';
}

export function parseIsoDateRange(
  startIso?: string | null,
  endIso?: string | null,
): {
  preset: DateRangePreset;
  bounds: DateRangeBounds | null;
  startDate: Date | null;
  endDate: Date | null;
} {
  const sRaw = startIso?.trim();
  const eRaw = endIso?.trim();
  if (!sRaw && !eRaw) {
    return { preset: 'all', bounds: null, startDate: null, endDate: null };
  }
  const start = sRaw ? new Date(sRaw) : null;
  const end = eRaw ? new Date(eRaw) : null;
  if (!start || !Number.isFinite(start.getTime()) || !end || !Number.isFinite(end.getTime())) {
    return { preset: 'all', bounds: null, startDate: null, endDate: null };
  }
  const bounds: DateRangeBounds = { start, end };
  const preset = inferPresetFromBounds(bounds);
  return {
    preset,
    bounds,
    startDate: startOfDay(start),
    endDate: inclusiveEndDate(bounds),
  };
}

export function resolveActiveBounds(
  preset: DateRangePreset,
  startDate: Date | null,
  endDate: Date | null,
): DateRangeBounds | null {
  if (preset === 'all') return null;
  if (preset !== 'custom') {
    return resolvePresetBounds(preset);
  }
  if (!startDate || !endDate) return null;
  return boundsFromCustomRange(startDate, endDate);
}

const DASHBOARD_DAY_PRESETS = new Set<DateRangePreset>(['7', '30', '90']);

/** Maps UI preset to dashboard API `days` or ISO `start_date` / `end_date`. */
export function buildDashboardFilterDates(
  preset: DateRangePreset,
  startDate: Date | null,
  endDate: Date | null,
): { days?: number; start_date?: string; end_date?: string } {
  if (preset === 'all') return {};
  if (DASHBOARD_DAY_PRESETS.has(preset)) {
    return { days: Number(preset) };
  }
  const bounds = resolveActiveBounds(preset, startDate, endDate);
  if (!bounds) return {};
  const iso = boundsToIsoQuery(bounds);
  return { start_date: iso.start_date, end_date: iso.end_date };
}

/** Playback/API pages that require bounds: map «all» to a rolling window preset. */
export function coercePresetForBoundedApi(
  preset: DateRangePreset,
  fallback: DateRangePreset = '30',
): DateRangePreset {
  return preset === 'all' ? fallback : preset;
}
