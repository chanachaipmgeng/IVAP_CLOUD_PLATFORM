import { TestBed } from '@angular/core/testing';
import { of, throwError } from 'rxjs';

import { AlarmStore, AlarmRowItem } from './alarm.store';
import { EventService } from '../services/event.service';
import { EventResponse } from '../models';

function row(over: Partial<AlarmRowItem> = {}): AlarmRowItem {
  return {
    id: over.id ?? Math.random().toString(36).slice(2),
    pipeline_id: null,
    event_type: 'ppe_violation',
    confidence: 0.9,
    at: new Date(),
    snapshot_url: null,
    clip_url: null,
    payload: null,
    camera_id: null,
    company_id: null,
    ...over,
  };
}

describe('AlarmStore', () => {
  let eventService: { getPendingCount: ReturnType<typeof vi.fn> };

  function setup() {
    TestBed.configureTestingModule({
      providers: [{ provide: EventService, useValue: eventService }],
    });
    return TestBed.inject(AlarmStore);
  }

  beforeEach(() => {
    eventService = { getPendingCount: vi.fn() };
  });

  it('refreshPendingCount populates count on success', () => {
    eventService.getPendingCount.mockReturnValue(of({ count: 7 }));
    const store = setup();

    store.refreshPendingCount();

    expect(store.pendingCount()).toBe(7);
    expect(store.loading()).toBe(false);
    expect(store.hasUnhandled()).toBe(true);
    expect(store.lastUpdatedAt()).not.toBeNull();
  });

  it('refreshPendingCount clears loading and keeps count on error', () => {
    eventService.getPendingCount.mockReturnValue(throwError(() => new Error('boom')));
    const store = setup();

    store.refreshPendingCount();

    expect(store.loading()).toBe(false);
    expect(store.pendingCount()).toBe(0);
    expect(store.hasUnhandled()).toBe(false);
  });

  it('increment/decrement clamp at zero', () => {
    eventService.getPendingCount.mockReturnValue(of({ count: 0 }));
    const store = setup();

    store.decrementPending(3);
    expect(store.pendingCount()).toBe(0); // never negative

    store.incrementPending(2);
    store.incrementPending();
    expect(store.pendingCount()).toBe(3);

    store.resetPending();
    expect(store.pendingCount()).toBe(0);
  });

  it('pushLive prepends and caps the latest buffer at 50', () => {
    eventService.getPendingCount.mockReturnValue(of({ count: 0 }));
    const store = setup();

    for (let i = 0; i < 60; i++) store.pushLive(row({ id: i, event_type: `t${i}` }));

    expect(store.latest().length).toBe(50);
    expect(store.latest()[0].id).toBe(59); // newest first
  });

  it('latestEventTypes returns up to 5 distinct types, newest first', () => {
    eventService.getPendingCount.mockReturnValue(of({ count: 0 }));
    const store = setup();

    store.pushLive(row({ id: 'a', event_type: 'dup' }));
    store.pushLive(row({ id: 'b', event_type: 'dup' }));
    ['one', 'two', 'three', 'four', 'five'].forEach((t, i) =>
      store.pushLive(row({ id: `x${i}`, event_type: t })),
    );

    const types = store.latestEventTypes();
    expect(types.length).toBe(5);
    expect(new Set(types).size).toBe(5); // distinct
    expect(types[0]).toBe('five'); // most recent first
  });

  it('markHandled drops the row and decrements the pending count', () => {
    eventService.getPendingCount.mockReturnValue(of({ count: 2 }));
    const store = setup();
    store.refreshPendingCount();
    store.pushLive(row({ id: 'keep' }));
    store.pushLive(row({ id: 'gone' }));

    store.markHandled('gone');

    expect(store.pendingCount()).toBe(1);
    expect(store.latest().some((e) => e.id === 'gone')).toBe(false);
    expect(store.latest().some((e) => e.id === 'keep')).toBe(true);
  });

  it('hydrateFromList maps API rows and caps at 50', () => {
    eventService.getPendingCount.mockReturnValue(of({ count: 0 }));
    const store = setup();

    const items = Array.from({ length: 60 }, (_v, i) => ({
      id: i,
      event_type: 'e',
      created_at: new Date().toISOString(),
    })) as unknown as EventResponse[];

    store.hydrateFromList(items);

    expect(store.latest().length).toBe(50);
    expect(store.latest()[0].at instanceof Date).toBe(true);
  });
});
