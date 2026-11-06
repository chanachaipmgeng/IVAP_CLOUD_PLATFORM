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
    // (~49% stmts / 51% lines, after the store specs). Ratchet upward as specs grow.
    coverage: {
      provider: 'v8',
      reporter: ['text-summary', 'json-summary'],
      thresholds: {
        statements: 47,
        branches: 43,
        functions: 45,
        lines: 49,
      },
    },
  },
});
