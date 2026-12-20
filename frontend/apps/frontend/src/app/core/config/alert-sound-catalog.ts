/**
 * Catalog of built-in alert sounds shipped in `assets/sounds/`.
 * The `id` is the stable key persisted in user preferences; `labelKey` is an
 * i18n key under `SETTINGS.SOUND_*`. Adding a sound = drop a file in
 * `assets/sounds/`, add an entry here, and add the label key to en/th JSON.
 */
export interface AlertSoundOption {
  id: string;
  file: string;
  labelKey: string;
}

export const ALERT_SOUND_NONE = 'none';

export const ALERT_SOUND_CATALOG: readonly AlertSoundOption[] = [
  { id: 'alert', file: 'assets/sounds/alert.wav', labelKey: 'SETTINGS.SOUND_OPT_ALERT' },
  { id: 'chime', file: 'assets/sounds/chime.wav', labelKey: 'SETTINGS.SOUND_OPT_CHIME' },
  { id: 'beep', file: 'assets/sounds/beep.wav', labelKey: 'SETTINGS.SOUND_OPT_BEEP' },
  { id: 'siren', file: 'assets/sounds/siren.wav', labelKey: 'SETTINGS.SOUND_OPT_SIREN' },
] as const;

export const DEFAULT_ALERT_SOUND_ID = 'alert';

/** Event-type codes offered for per-type sound overrides in the settings UI. */
export const ALERT_SOUND_EVENT_TYPES: readonly string[] = [
  'fire_alarm',
  'smoke_alarm',
  'safety_helmet',
  'pedestrian_intrusion',
  'fall_detection',
  'smoking_detected',
  'line_cross',
  'face_recognition',
  'count_updated',
] as const;

export function alertSoundFile(id: string): string | null {
  const opt = ALERT_SOUND_CATALOG.find((s) => s.id === id);
  return opt ? opt.file : null;
}
