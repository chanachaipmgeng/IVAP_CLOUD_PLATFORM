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
    {
      name: 'chromium',
      use: {
        ...devices['Desktop Chrome'],
        // CI installs bundled Chromium; locally use system Chrome when disk is tight.
        ...(process.env.CI ? {} : { channel: 'chrome' as const }),
      },
    },
  ],
});
