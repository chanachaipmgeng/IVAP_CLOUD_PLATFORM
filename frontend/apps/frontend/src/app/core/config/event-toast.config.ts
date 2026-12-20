import { IndividualConfig } from 'ngx-toastr';

/** Default detection-toast duration when the tenant has not set one. */
export const DEFAULT_EVENT_TOAST_SECONDS = 9;
export const MIN_EVENT_TOAST_SECONDS = 3;
export const MAX_EVENT_TOAST_SECONDS = 30;

const DEFAULT_TOAST_TIMEOUT_MS = DEFAULT_EVENT_TOAST_SECONDS * 1000;
const DEFAULT_TOAST_EXTENDED_MS = 3000;

/** Clamp a stored or entered toast duration to the allowed 3–30 second range. */
export function clampEventToastSeconds(value: unknown): number {
  const n = typeof value === 'number' ? value : Number(value);
  if (!Number.isFinite(n)) return DEFAULT_EVENT_TOAST_SECONDS;
  const seconds = Math.round(n);
  if (seconds < MIN_EVENT_TOAST_SECONDS || seconds > MAX_EVENT_TOAST_SECONDS) {
    return DEFAULT_EVENT_TOAST_SECONDS;
  }
  return seconds;
}

/** Convert toast seconds into ngx-toastr timeouts, keeping the original 9s / 3s ratio. */
export function eventDetectionToastDurations(seconds: number): {
  timeOut: number;
  extendedTimeOut: number;
} {
  const timeOut = clampEventToastSeconds(seconds) * 1000;
  return {
    timeOut,
    extendedTimeOut: Math.round(
      timeOut * (DEFAULT_TOAST_EXTENDED_MS / DEFAULT_TOAST_TIMEOUT_MS),
    ),
  };
}

/** Shared ngx-toastr options for live detection / event alerts (top-right, M3 surface). */
export const EVENT_DETECTION_TOAST_CONFIG: Partial<IndividualConfig> = {
  timeOut: DEFAULT_TOAST_TIMEOUT_MS,
  extendedTimeOut: DEFAULT_TOAST_EXTENDED_MS,
  progressBar: true,
  progressAnimation: 'decreasing',
  positionClass: 'toast-top-right',
  toastClass: 'ngx-toastr m3-toast m3-toast--event',
  titleClass: 'm3-toast-title',
  messageClass: 'm3-toast-message',
  tapToDismiss: false,
  closeButton: true,
  easeTime: 350,
  newestOnTop: true,
  enableHtml: true,
};

/** Toast skin when a snapshot image is included (wider card, no left icon gutter). */
export const EVENT_DETECTION_TOAST_MEDIA_CLASS =
  'ngx-toastr m3-toast m3-toast--event m3-toast--event-media';
