import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { AlertSoundService } from './alert-sound.service';
import { PipelineResponse } from '../models';

function pipeline(id: string, alertSound: Record<string, unknown>): PipelineResponse {
  return { id, ai_config: { alert_sound: alertSound } } as unknown as PipelineResponse;
}

describe('AlertSoundService.resolveSoundId', () => {
  let svc: AlertSoundService;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    svc = TestBed.inject(AlertSoundService);
  });

  it('falls back to the built-in default when nothing is configured', () => {
    expect(svc.resolveSoundId('fire_alarm')).toBe('alert');
  });

  it('uses tenant default then tenant per-type override', () => {
    svc.applyRegistry({
      default_sound: 'chime',
      by_type: { fire_alarm: 'siren' },
      custom_sounds: [],
      toast_seconds: 9,
      toast_by_type: {},
    });
    expect(svc.resolveSoundId('other_event')).toBe('chime');
    expect(svc.resolveSoundId('fire_alarm')).toBe('siren');
  });

  it('lets a pipeline override beat the tenant registry', () => {
    svc.applyRegistry({
      default_sound: 'chime',
      by_type: { fire_alarm: 'siren' },
      custom_sounds: [],
      toast_seconds: 9,
      toast_by_type: {},
    });
    svc.setPipelineOverride(
      pipeline('p1', { default: 'beep', by_type: { fall_detection: 'siren' } }),
    );

    // pipeline per-type wins over everything
    expect(svc.resolveSoundId('fall_detection', 'p1')).toBe('siren');
    // pipeline default wins over tenant default AND tenant per-type
    expect(svc.resolveSoundId('other_event', 'p1')).toBe('beep');
    expect(svc.resolveSoundId('fire_alarm', 'p1')).toBe('beep');
    // unknown pipeline id → back to tenant registry
    expect(svc.resolveSoundId('fire_alarm', 'pX')).toBe('siren');
  });

  it('resolves a tenant custom sound id', () => {
    svc.applyRegistry({
      default_sound: 'custom_ab12',
      by_type: {},
      custom_sounds: [{ id: 'custom_ab12', label: 'Horn', url: '/tenant-sounds/x.mp3' }],
      toast_seconds: 9,
      toast_by_type: {},
    });
    expect(svc.resolveSoundId('anything')).toBe('custom_ab12');
    expect(svc.customSounds()).toHaveLength(1);
  });

  it('drops a pipeline override when its ai_config no longer carries alert_sound', () => {
    svc.setPipelineOverride(pipeline('p1', { default: 'beep' }));
    expect(svc.resolveSoundId('any', 'p1')).toBe('beep');
    svc.setPipelineOverride({ id: 'p1', ai_config: {} } as unknown as PipelineResponse);
    expect(svc.resolveSoundId('any', 'p1')).toBe('alert');
  });
});

describe('AlertSoundService.resolveToastSeconds', () => {
  let svc: AlertSoundService;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    svc = TestBed.inject(AlertSoundService);
  });

  it('falls back to 9 seconds when nothing is configured', () => {
    expect(svc.resolveToastSeconds('fire_alarm')).toBe(9);
  });

  it('uses the tenant default, then a per-type override', () => {
    svc.applyRegistry({
      default_sound: 'alert',
      by_type: {},
      custom_sounds: [],
      toast_seconds: 12,
      toast_by_type: { fire_alarm: 20, count_updated: 5 },
    });
    expect(svc.resolveToastSeconds('other_event')).toBe(12);
    expect(svc.resolveToastSeconds('fire_alarm')).toBe(20);
    expect(svc.resolveToastSeconds('count_updated')).toBe(5);
  });
});
