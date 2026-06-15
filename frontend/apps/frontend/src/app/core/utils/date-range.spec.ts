import {
  addDays,
  boundsFromCustomRange,
  buildDashboardFilterDates,
  coercePresetForBoundedApi,
  endOfDayExclusive,
  resolvePresetBounds,
  startOfDay,
} from './date-range';

describe('date-range utils', () => {
  describe('startOfDay / endOfDayExclusive', () => {
    it('zeroes the time component for startOfDay', () => {
      const d = new Date(2026, 5, 8, 13, 45, 30, 500);
      const s = startOfDay(d);
      expect(s.getHours()).toBe(0);
      expect(s.getMinutes()).toBe(0);
      expect(s.getSeconds()).toBe(0);
      expect(s.getDate()).toBe(8);
    });

    it('endOfDayExclusive is midnight of the following day', () => {
      const e = endOfDayExclusive(new Date(2026, 5, 8, 13, 0, 0));
      expect(e.getDate()).toBe(9);
      expect(e.getHours()).toBe(0);
    });
  });

  describe('addDays', () => {
    it('moves forward and backward without mutating the input', () => {
      const base = new Date(2026, 0, 31);
      const next = addDays(base, 1);
      expect(next.getMonth()).toBe(1); // rolls into February
      expect(next.getDate()).toBe(1);
      expect(base.getDate()).toBe(31); // original untouched
      expect(addDays(base, -1).getDate()).toBe(30);
    });
  });

  describe('resolvePresetBounds', () => {
    it('returns null for the "all" preset', () => {
      expect(resolvePresetBounds('all')).toBeNull();
    });

    it('spans 7 calendar days inclusive for the "7" preset', () => {
      const today = new Date(2026, 5, 8, 10, 0, 0);
      const bounds = resolvePresetBounds('7', today)!;
      expect(bounds.start).toEqual(startOfDay(addDays(today, -6)));
      expect(bounds.end).toEqual(endOfDayExclusive(today));
    });
  });

  describe('boundsFromCustomRange', () => {
    it('rejects an inverted range', () => {
      expect(
        boundsFromCustomRange(new Date(2026, 5, 10), new Date(2026, 5, 1)),
      ).toBeNull();
    });

    it('accepts a same-day range as a single exclusive day', () => {
      const day = new Date(2026, 5, 8);
      const bounds = boundsFromCustomRange(day, day)!;
      expect(bounds.start).toEqual(startOfDay(day));
      expect(bounds.end).toEqual(endOfDayExclusive(day));
    });
  });

  describe('buildDashboardFilterDates', () => {
    it('maps rolling day-presets to a numeric `days` param', () => {
      expect(buildDashboardFilterDates('30', null, null)).toEqual({ days: 30 });
    });

    it('returns an empty filter for "all"', () => {
      expect(buildDashboardFilterDates('all', null, null)).toEqual({});
    });
  });

  describe('coercePresetForBoundedApi', () => {
    it('replaces "all" with the bounded fallback', () => {
      expect(coercePresetForBoundedApi('all')).toBe('30');
      expect(coercePresetForBoundedApi('all', '7')).toBe('7');
    });

    it('leaves an already-bounded preset unchanged', () => {
      expect(coercePresetForBoundedApi('24h')).toBe('24h');
    });
  });
});
