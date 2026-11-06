import { defineConfig, devices } from '@playwright/test';

/**
 * Playwright E2E smoke config. Runs against an already-running stack
 * (compose / staging) — set PLAYWRIGHT_BASE_URL and E2E_EMAIL / E2E_PASSWORD.
 */
export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  expect: { timeout: 10_000 },
  fullyParallel: true,
  retries: process.env.CI ? 2 : 0,
  reporter: process.env.CI ? [['github'], ['list']] : [['list']],
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL ?? 'http://localhost:4200',
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
  },
  projects: [
    // Logs in once and saves storage state — /auth/login is rate-limited to
    // 5/min per IP, so a parallel suite must not log in per spec.
    {
      name: 'setup',
      testMatch: /auth\.setup\.ts/,
      use: {
        ...devices['Desktop Chrome'],
        ...(process.env.CI ? {} : { channel: 'chrome' as const }),
      },
    },
    {
      name: 'chromium',
      dependencies: ['setup'],
      // render-smoke is its own project (no API / no auth.setup dependency).
      testIgnore: [/auth\.setup\.ts/, /render-smoke\.spec\.ts/],
      use: {
        ...devices['Desktop Chrome'],
        // CI installs bundled Chromium; locally use system Chrome when disk is tight.
        ...(process.env.CI ? {} : { channel: 'chrome' as const }),
        // Specs start authenticated; those testing the login page itself opt
        // out with `test.use({ storageState: { cookies: [], origins: [] } })`.
        storageState: 'e2e/.auth/tenant.json',
      },
    },
    // Static nginx artifact only (CI render-smoke). Must NOT depend on `setup` —
    // Playwright always runs project dependencies even when the CLI filter is
    // `render-smoke`, and auth.setup needs a live /api backend.
    {
      name: 'render-smoke',
      testMatch: /render-smoke\.spec\.ts/,
      use: {
        ...devices['Desktop Chrome'],
        ...(process.env.CI ? {} : { channel: 'chrome' as const }),
        storageState: { cookies: [], origins: [] },
      },
    },
  ],
});
