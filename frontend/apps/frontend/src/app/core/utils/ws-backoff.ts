/**
 * Reconnect backoff delay (ms) for live WebSocket streams.
 *
 * Exponential growth (1s, 2s, 4s, … capped at `maxMs`) with **equal jitter**:
 * the actual delay is a random value between 50 % and 100 % of the exponential
 * step. Without jitter, every client that dropped when the server restarted
 * would reconnect on the exact same schedule and stampede the server the moment
 * it comes back (a thundering herd). Spreading the retries smooths recovery.
 *
 * @param retryCount 1-based attempt number (first retry = 1).
 * @param maxMs      Upper bound for the exponential step (default 30s).
 */
export function wsBackoffDelayMs(retryCount: number, maxMs = 30_000): number {
  const attempt = Math.max(1, Math.floor(retryCount));
  const step = Math.min(2 ** (attempt - 1) * 1000, maxMs);
  // Equal jitter: half fixed, half random → delay ∈ [step/2, step].
  const half = step / 2;
  return half + Math.random() * half;
}
