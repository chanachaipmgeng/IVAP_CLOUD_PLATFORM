import { Injectable, effect, inject, signal } from '@angular/core';
import { catchError, of, tap } from 'rxjs';
import {
  ALERT_SOUND_NONE,
  DEFAULT_ALERT_SOUND_ID,
  alertSoundFile,
} from '../config/alert-sound-catalog';
import {
  DEFAULT_EVENT_TOAST_SECONDS,
  clampEventToastSeconds,
} from '../config/event-toast.config';
import { SettingService } from './setting.service';
import { PipelineService } from './pipeline.service';
import { CustomSound, PipelineResponse, SoundRegistryResponse } from '../models';
import { resolveApiMediaUrl } from '../utils/api-media-url';

const K_ENABLED = 'ivap.sound.enabled';
const K_VOLUME = 'ivap.sound.volume';

/** Per-pipeline sound override stored in ``ai_config.alert_sound``. */
interface PipelineSoundOverride {
  default?: string;
  by_type?: Record<string, string>;
}

function extractPipelineOverride(aiConfig: unknown): PipelineSoundOverride | null {
  if (!aiConfig || typeof aiConfig !== 'object') return null;
  const raw = (aiConfig as Record<string, unknown>)['alert_sound'];
  if (!raw || typeof raw !== 'object') return null;
  const src = raw as Record<string, unknown>;
  const out: PipelineSoundOverride = {};
  if (typeof src['default'] === 'string' && src['default']) out.default = src['default'];
  if (src['by_type'] && typeof src['by_type'] === 'object') {
    const byType: Record<string, string> = {};
    for (const [k, v] of Object.entries(src['by_type'] as Record<string, unknown>)) {
      if (typeof v === 'string' && v) byType[k] = v;
    }
    if (Object.keys(byType).length) out.by_type = byType;
  }
  return out.default || out.by_type ? out : null;
}

/**
 * Alert-sound playback + preferences, split across two layers:
 *
 * - **Per-device** (`enabled`, `volume`): stored in `localStorage`, so each
 *   operator controls their own machine's mute/volume.
 * - **Tenant registry** (`defaultSound`, `byType`): the company-wide "event
 *   sound registry" loaded from `GET /settings/sound-registry` and managed by
 *   admins — shared across everyone. Loaded via {@link loadRegistry}.
 *
 * Sound resolution for an event type: tenant `byType[type]` → tenant default →
 * built-in default. (Per-pipeline overrides plug in here in a later phase.)
 *
 * Browser autoplay policy blocks audio until the first user gesture, so the
 * first play is deferred until {@link unlock} runs (wired on first click/key).
 */
@Injectable({ providedIn: 'root' })
export class AlertSoundService {
  private readonly settingService = inject(SettingService);
  private readonly pipelineService = inject(PipelineService);

  private readonly _enabled = signal<boolean>(this.readBool(K_ENABLED, true));
  private readonly _volume = signal<number>(this.readVolume());
  private readonly _defaultSound = signal<string>(DEFAULT_ALERT_SOUND_ID);
  private readonly _byType = signal<Record<string, string>>({});
  private readonly _customSounds = signal<CustomSound[]>([]);
  private readonly _toastSeconds = signal<number>(DEFAULT_EVENT_TOAST_SECONDS);
  private readonly _toastByType = signal<Record<string, number>>({});
  private readonly _registryLoaded = signal<boolean>(false);
  /** pipeline id -> override, sourced from each pipeline's ai_config.alert_sound. */
  private readonly _pipelineOverrides = signal<Record<string, PipelineSoundOverride>>({});

  readonly enabled = this._enabled.asReadonly();
  readonly volume = this._volume.asReadonly();
  readonly defaultSound = this._defaultSound.asReadonly();
  readonly byType = this._byType.asReadonly();
  readonly customSounds = this._customSounds.asReadonly();
  readonly toastSeconds = this._toastSeconds.asReadonly();
  readonly toastByType = this._toastByType.asReadonly();
  readonly registryLoaded = this._registryLoaded.asReadonly();

  /** Cached <audio> elements keyed by sound id, reused across plays. */
  private readonly pool = new Map<string, HTMLAudioElement>();
  private unlocked = false;

  constructor() {
    effect(() => this.writeString(K_ENABLED, this._enabled() ? '1' : '0'));
    effect(() => this.writeString(K_VOLUME, String(this._volume())));

    if (typeof window !== 'undefined') {
      const onGesture = () => this.unlock();
      window.addEventListener('pointerdown', onGesture, { once: true });
      window.addEventListener('keydown', onGesture, { once: true });
    }
  }

  /** Fetch the tenant sound registry (safe for any authenticated user). */
  loadRegistry(): void {
    this.settingService
      .getSoundRegistry()
      .pipe(
        tap((reg) => this.applyRegistry(reg)),
        catchError(() => of(null)),
      )
      .subscribe();
  }

  /** Fetch per-pipeline sound overrides (one entry per pipeline with alert_sound). */
  loadPipelineOverrides(): void {
    this.pipelineService
      .list()
      .pipe(
        tap((pipelines) => {
          const map: Record<string, PipelineSoundOverride> = {};
          for (const p of pipelines) {
            const override = extractPipelineOverride(p.ai_config);
            if (override) map[p.id] = override;
          }
          this._pipelineOverrides.set(map);
        }),
        catchError(() => of(null)),
      )
      .subscribe();
  }

  /** Update a single pipeline's override in the cache (call after saving a pipeline). */
  setPipelineOverride(pipeline: PipelineResponse | null | undefined): void {
    if (!pipeline?.id) return;
    const override = extractPipelineOverride(pipeline.ai_config);
    this._pipelineOverrides.update((m) => {
      const next = { ...m };
      if (override) next[pipeline.id] = override;
      else delete next[pipeline.id];
      return next;
    });
  }

  /** Apply a registry payload to the in-memory signals (after load or save). */
  applyRegistry(reg: SoundRegistryResponse | null | undefined): void {
    if (!reg) return;
    this._defaultSound.set(reg.default_sound || DEFAULT_ALERT_SOUND_ID);
    this._byType.set({ ...(reg.by_type ?? {}) });
    this._toastSeconds.set(clampEventToastSeconds(reg.toast_seconds ?? DEFAULT_EVENT_TOAST_SECONDS));
    const toastByType: Record<string, number> = {};
    for (const [eventType, seconds] of Object.entries(reg.toast_by_type ?? {})) {
      const clamped = clampEventToastSeconds(seconds);
      if (clamped === seconds) toastByType[eventType] = clamped;
    }
    this._toastByType.set(toastByType);
    const customs = reg.custom_sounds ?? [];
    this._customSounds.set([...customs]);
    // Custom sound files may have changed URL — drop stale cache entries.
    for (const c of customs) this.pool.delete(c.id);
    this._registryLoaded.set(true);
    if (this.unlocked) this.primeSounds();
  }

  setEnabled(value: boolean): void {
    this._enabled.set(value);
  }

  /** Back-compat with the old DetectionAlertService.setMuted(). */
  setMuted(muted: boolean): void {
    this._enabled.set(!muted);
  }

  setVolume(value: number): void {
    this._volume.set(Math.max(0, Math.min(1, value)));
  }

  /**
   * Resolve the sound id for an event ('none' means silent). Precedence:
   * pipeline by_type → pipeline default → tenant by_type → tenant default → built-in.
   */
  resolveSoundId(eventType: string | null | undefined, pipelineId?: string | null): string {
    const t = String(eventType ?? '').trim();
    const pipe = pipelineId ? this._pipelineOverrides()[pipelineId] : undefined;
    if (pipe) {
      if (t && pipe.by_type?.[t]) return pipe.by_type[t];
      if (pipe.default) return pipe.default;
    }
    const override = t ? this._byType()[t] : undefined;
    return override ?? this._defaultSound();
  }

  /**
   * Resolve detection-toast duration in seconds.
   * Per-type override wins over the tenant default, then the built-in 9 seconds.
   */
  resolveToastSeconds(eventType: string | null | undefined): number {
    const t = String(eventType ?? '').trim();
    const override = t ? this._toastByType()[t] : undefined;
    return override ?? this._toastSeconds();
  }

  /** Play the resolved sound for the given event (no-op when disabled). */
  play(eventType?: string | null, pipelineId?: string | null): void {
    if (!this._enabled()) return;
    this.playSoundId(this.resolveSoundId(eventType, pipelineId));
  }

  /** Play a specific sound regardless of type mapping — used by the UI preview. */
  preview(id: string): void {
    this.unlock();
    this.playSoundId(id, true);
  }

  private playSoundId(id: string, ignoreEnabled = false): void {
    if (!ignoreEnabled && !this._enabled()) return;
    if (!id || id === ALERT_SOUND_NONE) return;
    const el = this.audioFor(id);
    if (!el) return;
    el.volume = this._volume();
    try {
      el.currentTime = 0;
      el.play().catch(() => {
        /* autoplay blocked or decode error — silent */
      });
    } catch {
      /* ignore */
    }
  }

  private audioFor(id: string): HTMLAudioElement | null {
    const cached = this.pool.get(id);
    if (cached) return cached;
    const src = this.sourceForId(id);
    if (!src) return null;
    try {
      const el = new Audio(src);
      el.preload = 'auto';
      this.pool.set(id, el);
      return el;
    } catch {
      return null;
    }
  }

  /** Resolve a sound id to a playable URL — built-in asset or tenant custom upload. */
  private sourceForId(id: string): string | null {
    const builtin = alertSoundFile(id);
    if (builtin) return builtin;
    const custom = this._customSounds().find((c) => c.id === id);
    return custom ? resolveApiMediaUrl(custom.url) : null;
  }

  /** Prime the currently-selected sounds after the first user gesture. */
  private unlock(): void {
    if (this.unlocked) return;
    this.unlocked = true;
    this.primeSounds();
  }

  private primeSounds(): void {
    const ids = new Set<string>([this._defaultSound(), ...Object.values(this._byType())]);
    ids.forEach((id) => this.audioFor(id));
  }

  private readBool(key: string, fallback: boolean): boolean {
    try {
      const raw = localStorage.getItem(key);
      return raw == null ? fallback : raw === '1';
    } catch {
      return fallback;
    }
  }

  private readVolume(): number {
    try {
      const raw = localStorage.getItem(K_VOLUME);
      const n = raw == null ? 0.5 : Number(raw);
      return Number.isFinite(n) ? Math.max(0, Math.min(1, n)) : 0.5;
    } catch {
      return 0.5;
    }
  }

  private writeString(key: string, value: string): void {
    try {
      localStorage.setItem(key, value);
    } catch {
      /* ignore quota */
    }
  }
}
