import { describe, expect, it } from 'vitest';
import {
  MAX_CONCURRENT_LIVE_PLAYERS,
  liveSlotIndices,
} from './live-player-limits';

describe('liveSlotIndices', () => {
  it('caps filled slots to MAX_CONCURRENT_LIVE_PLAYERS', () => {
    const ids = ['a', 'b', 'c', 'd', 'e', 'f', '', '', 'g'];
    const live = liveSlotIndices(ids);
    expect(MAX_CONCURRENT_LIVE_PLAYERS).toBe(4);
    expect([...live].sort((x, y) => x - y)).toEqual([0, 1, 2, 3]);
    expect(live.has(4)).toBe(false);
    expect(live.has(8)).toBe(false);
  });

  it('skips empty slots when choosing the first N live indices', () => {
    const ids = ['', 'p1', '', 'p2', 'p3', 'p4', 'p5'];
    const live = liveSlotIndices(ids);
    expect([...live].sort((x, y) => x - y)).toEqual([1, 3, 4, 5]);
    expect(live.has(6)).toBe(false);
  });
});
