import { wsBackoffDelayMs } from './ws-backoff';

describe('wsBackoffDelayMs', () => {
  it('stays within [step/2, step] for the first attempt (step = 1000ms)', () => {
    for (let i = 0; i < 100; i++) {
      const d = wsBackoffDelayMs(1);
      expect(d).toBeGreaterThanOrEqual(500);
      expect(d).toBeLessThanOrEqual(1000);
    }
  });

  it('grows exponentially across attempts (upper bound doubles)', () => {
    // step = 2^(n-1) * 1000 → attempt 4 step = 8000ms, so delay ∈ [4000, 8000].
    for (let i = 0; i < 100; i++) {
      const d = wsBackoffDelayMs(4);
      expect(d).toBeGreaterThanOrEqual(4000);
      expect(d).toBeLessThanOrEqual(8000);
    }
  });

  it('never exceeds the cap', () => {
    for (let i = 0; i < 100; i++) {
      const d = wsBackoffDelayMs(50, 30_000);
      expect(d).toBeGreaterThanOrEqual(15_000);
      expect(d).toBeLessThanOrEqual(30_000);
    }
  });

  it('applies jitter (successive delays for the same attempt differ)', () => {
    const samples = new Set<number>();
    for (let i = 0; i < 20; i++) samples.add(wsBackoffDelayMs(5));
    // With continuous jitter, 20 samples should not collapse to one value.
    expect(samples.size).toBeGreaterThan(1);
  });

  it('clamps fractional / sub-1 attempts to the first step', () => {
    const d = wsBackoffDelayMs(0.4);
    expect(d).toBeGreaterThanOrEqual(500);
    expect(d).toBeLessThanOrEqual(1000);
  });
});
