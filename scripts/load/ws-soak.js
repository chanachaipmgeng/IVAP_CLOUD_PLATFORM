// k6 soak test — hold many concurrent detection-overlay WebSocket connections.
//
// Run:
//   k6 run -e WS_URL=wss://staging.example.com -e PIPELINE_ID=<id> -e TOKEN=<jwt> \
//          scripts/load/ws-soak.js
//
// Verifies the /ws/detections fan-out holds N idle viewers without errors —
// the path the bbox overlay subscribes to. Skips cleanly if WS_URL/PIPELINE_ID
// are not provided.
import ws from 'k6/ws';
import { check } from 'k6';

const WS_URL = (__ENV.WS_URL || '').replace(/\/$/, '');
const PIPELINE_ID = __ENV.PIPELINE_ID || '';
const TOKEN = __ENV.TOKEN || '';

export const options = {
  vus: Number(__ENV.VUS || 50),
  duration: __ENV.DURATION || '2m',
  thresholds: {
    ws_connecting: ['p(95)<1000'], // connection setup < 1s p95
  },
};

export default function () {
  if (!WS_URL || !PIPELINE_ID) {
    return; // not configured — no-op so the script stays runnable everywhere
  }
  const url = `${WS_URL}/ws/detections/${PIPELINE_ID}?token=${TOKEN}`;
  const res = ws.connect(url, {}, (socket) => {
    socket.on('open', () => {});
    socket.setTimeout(() => socket.close(), 30_000); // hold 30s then drop
  });
  check(res, { 'ws handshake 101': (r) => r && r.status === 101 });
}
