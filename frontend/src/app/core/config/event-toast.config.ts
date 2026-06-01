import { IndividualConfig } from 'ngx-toastr';

/** Shared ngx-toastr options for live detection / event alerts (top-right, cyber glass). */
export const EVENT_DETECTION_TOAST_CONFIG: Partial<IndividualConfig> = {
  timeOut: 9000,
  extendedTimeOut: 3000,
  progressBar: true,
  progressAnimation: 'decreasing',
  positionClass: 'toast-top-right',
  toastClass: 'ngx-toastr cyber-toast cyber-toast--event',
  titleClass: 'cyber-toast-title',
  messageClass: 'cyber-toast-message',
  tapToDismiss: false,
  closeButton: true,
  easeTime: 350,
  newestOnTop: true,
  enableHtml: true,
};

/** Toast skin when a snapshot image is included (wider card, no left icon gutter). */
export const EVENT_DETECTION_TOAST_MEDIA_CLASS =
  'ngx-toastr cyber-toast cyber-toast--event cyber-toast--event-media';
