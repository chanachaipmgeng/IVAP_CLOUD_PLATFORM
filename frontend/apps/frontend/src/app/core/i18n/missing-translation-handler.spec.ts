import { IvapMissingTranslationHandler } from './missing-translation-handler';

/** isDevMode() is true under Vitest (prod mode is never enabled), so the dev
 *  branch (warn + ⟦key⟧ marker) is what these assertions exercise. */
function handler() {
  return new IvapMissingTranslationHandler();
}

describe('IvapMissingTranslationHandler', () => {
  it('returns a visible marker for a missing key (dev)', () => {
    const out = handler().handle({ key: 'A.B', translateService: null as never });
    expect(out).toBe('⟦A.B⟧');
  });

  it('prefers a string `default` interpolation param over the marker', () => {
    const out = handler().handle({
      key: 'A.B',
      translateService: null as never,
      interpolateParams: { default: 'Fallback text' },
    });
    expect(out).toBe('Fallback text');
  });

  it('ignores a non-string / empty default and falls back to the marker', () => {
    const h = handler();
    expect(
      h.handle({ key: 'A.B', translateService: null as never, interpolateParams: { default: '' } }),
    ).toBe('⟦A.B⟧');
    expect(
      h.handle({ key: 'A.C', translateService: null as never, interpolateParams: { default: 42 } }),
    ).toBe('⟦A.C⟧');
  });

  it('warns only once per missing key', () => {
    const spy = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const h = handler();
    h.handle({ key: 'DUP.KEY', translateService: null as never });
    h.handle({ key: 'DUP.KEY', translateService: null as never });
    const forKey = spy.mock.calls.filter((c) => String(c[0]).includes('DUP.KEY'));
    expect(forKey).toHaveLength(1);
    spy.mockRestore();
  });
});
