/**
 * Lighthouse CI soft gates for marketing + auth entry points.
 * Thresholds are deliberately lenient so the first land stays green;
 * ratchet LCP/TBT after collecting a stable baseline.
 *
 * Run (when @lhci/cli is available):
 *   npx lhci autorun --config=./.lighthouserc.cjs
 */
module.exports = {
  ci: {
    collect: {
      url: [
        'http://127.0.0.1:4200/',
        'http://127.0.0.1:4200/login',
      ],
      numberOfRuns: 1,
      settings: {
        preset: 'desktop',
        // Skip network-heavy audits that flake without a full stack.
        skipAudits: ['uses-http2', 'bf-cache'],
      },
    },
    assert: {
      assertions: {
        'categories:performance': ['warn', { minScore: 0.5 }],
        'categories:accessibility': ['warn', { minScore: 0.7 }],
        'first-contentful-paint': ['warn', { maxNumericValue: 4000 }],
        'largest-contentful-paint': ['warn', { maxNumericValue: 6000 }],
        'total-blocking-time': ['warn', { maxNumericValue: 800 }],
        'cumulative-layout-shift': ['warn', { maxNumericValue: 0.25 }],
      },
    },
    upload: {
      target: 'temporary-public-storage',
    },
  },
};
