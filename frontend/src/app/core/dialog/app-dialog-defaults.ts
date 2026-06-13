/** ฟิลด์ที่ใช้จัดกรอบ MatDialog ให้สอดคล้องทั้งแอป */
export interface AppDialogFrameDefaults {
  width: string;
  maxWidth: string;
  maxHeight: string;
  panelClass: string;
  autoFocus: boolean;
}

/**
 * Glass frosted dialog shell — legacy; prefer **`APP_M3_DIALOG_DEFAULTS`** for new UI.
 *
 * ใช้แบบ: ``this.dialog.open(FooComponent, { ...APP_M3_DIALOG_DEFAULTS, data: … })``
 *
 * ถ้า modal ใดต้องการขนาดต่างออกไป ให้เขียนทับหลัง spread เช่น
 * ``{ ...APP_DIALOG_DEFAULTS, width: 'min(520px, 94vw)', maxWidth: '96vw' }``
 */
export const APP_DIALOG_DEFAULTS: AppDialogFrameDefaults = {
  width: 'min(960px, 96vw)',
  maxWidth: 'min(1200px, 98vw)',
  maxHeight: '92vh',
  panelClass: 'app-standard-dialog-pane',
  autoFocus: false,
};

/** Stock M3 dialog shell (no frosted glass) — use inside `.ivap-m3-native` pages. */
export const APP_M3_DIALOG_DEFAULTS: AppDialogFrameDefaults = {
  ...APP_DIALOG_DEFAULTS,
  panelClass: 'app-m3-dialog-pane',
};
