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
  },
});
