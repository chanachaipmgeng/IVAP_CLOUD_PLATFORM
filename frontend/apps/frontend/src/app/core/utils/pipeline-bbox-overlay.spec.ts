import { PipelineResponse } from '../models';
import {
  DEFAULT_WEBRTC_OVERLAY_DELAY_MS,
  webrtcOverlayDelayMs,
} from './pipeline-bbox-overlay';

/** Minimal pipeline stub — only ``ai_config`` matters for the delay helper. */
function pipe(aiConfig?: Record<string, unknown>): PipelineResponse {
  return { ai_config: aiConfig } as unknown as PipelineResponse;
}

describe('webrtcOverlayDelayMs', () => {
  it('falls back to the default for null/undefined pipeline', () => {
    expect(webrtcOverlayDelayMs(null)).toBe(DEFAULT_WEBRTC_OVERLAY_DELAY_MS);
    expect(webrtcOverlayDelayMs(undefined)).toBe(DEFAULT_WEBRTC_OVERLAY_DELAY_MS);
  });

  it('falls back to the default when the override is absent', () => {
    expect(webrtcOverlayDelayMs(pipe({}))).toBe(DEFAULT_WEBRTC_OVERLAY_DELAY_MS);
    expect(webrtcOverlayDelayMs(pipe(undefined))).toBe(
      DEFAULT_WEBRTC_OVERLAY_DELAY_MS,
    );
  });

  it('honours a numeric override', () => {
    expect(webrtcOverlayDelayMs(pipe({ webrtc_overlay_delay_ms: 250 }))).toBe(250);
  });

  it('accepts a numeric string override', () => {
    expect(webrtcOverlayDelayMs(pipe({ webrtc_overlay_delay_ms: '600' }))).toBe(
      600,
    );
  });

  it('allows 0 (disable the delay)', () => {
    expect(webrtcOverlayDelayMs(pipe({ webrtc_overlay_delay_ms: 0 }))).toBe(0);
  });

  it('clamps to the 2000ms ceiling', () => {
    expect(webrtcOverlayDelayMs(pipe({ webrtc_overlay_delay_ms: 99999 }))).toBe(
      2000,
    );
  });

  it('falls back to the default for negative / non-numeric values', () => {
    expect(webrtcOverlayDelayMs(pipe({ webrtc_overlay_delay_ms: -100 }))).toBe(
      DEFAULT_WEBRTC_OVERLAY_DELAY_MS,
    );
    expect(webrtcOverlayDelayMs(pipe({ webrtc_overlay_delay_ms: 'fast' }))).toBe(
      DEFAULT_WEBRTC_OVERLAY_DELAY_MS,
    );
  });
});
