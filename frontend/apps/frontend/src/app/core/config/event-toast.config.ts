import { IndividualConfig } from 'ngx-toastr';

/** Shared ngx-toastr options for live detection / event alerts (top-right, M3 surface). */
export const EVENT_DETECTION_TOAST_CONFIG: Partial<IndividualConfig> = {
  timeOut: 9000,
  extendedTimeOut: 3000,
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
