import {
  DEFAULT_EVENT_TOAST_SECONDS,
  eventDetectionToastDurations,
} from './event-toast.config';

describe('eventDetectionToastDurations', () => {
  it('keeps the default 9 second toast and 3 second hover extension', () => {
    expect(eventDetectionToastDurations(DEFAULT_EVENT_TOAST_SECONDS)).toEqual({
      timeOut: 9000,
      extendedTimeOut: 3000,
    });
  });

  it('scales a per-type duration and keeps the hover extension proportional', () => {
    expect(eventDetectionToastDurations(12)).toEqual({
      timeOut: 12000,
      extendedTimeOut: 4000,
    });
  });
});
