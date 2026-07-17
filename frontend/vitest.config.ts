import { defineConfig } from 'vitest/config';

// Loaded by @angular/build:unit-test (runnerConfig). The default `forks` pool
// can fail to spin up workers on Windows ("Timeout waiting for worker to
// respond"); the threads pool is reliable across platforms for our pure-logic
// unit tests.
export default defineConfig({
  test: {
    pool: 'threads',
    poolOptions: {
      threads: {
        singleThread: true,
      },
    },
    // Coverage gate (enabled in CI via `ng test --coverage`). Scope = the files
    // the specs exercise; thresholds set just below the current baseline
    // (~45% stmts / 47% lines). Ratchet upward as specs grow.
    coverage: {
      provider: 'v8',
      reporter: ['text-summary', 'json-summary'],
      thresholds: {
        statements: 40,
        branches: 38,
        functions: 30,
        lines: 40,
      },
    },
  },
});
