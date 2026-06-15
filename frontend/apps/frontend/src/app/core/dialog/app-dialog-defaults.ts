/** ฟิลด์ที่ใช้จัดกรอบ MatDialog ให้สอดคล้องทั้งแอป */
export interface AppDialogFrameDefaults {
  width: string;
  maxWidth: string;
  maxHeight: string;
  panelClass: string;
  autoFocus: boolean;
}

/** Canonical M3 dialog shell — opaque surface, 16px radius. */
export const APP_M3_DIALOG_DEFAULTS: AppDialogFrameDefaults = {
  width: 'min(960px, 96vw)',
  maxWidth: 'min(1200px, 98vw)',
  maxHeight: '92vh',
  panelClass: 'app-m3-dialog-pane',
  autoFocus: false,
};

/**
 * Alias of **`APP_M3_DIALOG_DEFAULTS`** — kept for existing spread sites.
 *
 * ใช้แบบ: ``this.dialog.open(FooComponent, { ...APP_M3_DIALOG_DEFAULTS, data: … })``
 *
 * ถ้า modal ใดต้องการขนาดต่างออกไป ให้เขียนทับหลัง spread เช่น
 * ``{ ...APP_M3_DIALOG_DEFAULTS, width: 'min(520px, 94vw)', maxWidth: '96vw' }``
 */
export const APP_DIALOG_DEFAULTS: AppDialogFrameDefaults = APP_M3_DIALOG_DEFAULTS;

/** MatSnackBar shell — spread into ``snackBar.open(message, action, { ...APP_M3_SNACKBAR_DEFAULTS })``. */
export const APP_M3_SNACKBAR_DEFAULTS = {
  panelClass: 'm3-snackbar' as const,
};

/** ngx-toastr shell — spread into ``provideToastr({ ...APP_M3_TOASTR_DEFAULTS, … })`` or per-call overrides. */
export const APP_M3_TOASTR_DEFAULTS = {
  toastClass: 'ngx-toastr m3-toast',
  titleClass: 'm3-toast-title',
  messageClass: 'm3-toast-message',
} as const;
