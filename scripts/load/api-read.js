// k6 load test — hot read paths (dashboard summary/aggregates + events list).
//
// Run (against a deployed/staging target — never prod without sign-off):
//   k6 run -e BASE_URL=https://staging.example.com -e TOKEN=<jwt> scripts/load/api-read.js
//
// TOKEN is a valid access token for a seeded tenant user. Thresholds below make
// the run FAIL (non-zero exit) if latency or error rate regress.
import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE_URL = (__ENV.BASE_URL || 'http://localhost:8000').replace(/\/$/, '');
const TOKEN = __ENV.TOKEN || '';

export const options = {
  stages: [
    { duration: '30s', target: 20 }, // ramp up to 20 VUs
    { duration: '1m', target: 20 },  // hold
    { duration: '15s', target: 0 },  // ramp down
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],            // < 1% errors
    http_req_duration: ['p(95)<500'],          // p95 < 500ms overall
    'http_req_duration{name:summary}': ['p(95)<400'],
    'http_req_duration{name:events}': ['p(95)<600'],
  },
};

const params = {
  headers: { Authorization: `Bearer ${TOKEN}`, Accept: 'application/json' },
};

export default function () {
  const summary = http.get(`${BASE_URL}/api/v1/dashboard/summary`, {
    ...params,
    tags: { name: 'summary' },
  });
  check(summary, { 'summary 200': (r) => r.status === 200 });

  const aggregates = http.get(`${BASE_URL}/api/v1/dashboard/aggregates`, {
    ...params,
    tags: { name: 'aggregates' },
  });
  check(aggregates, { 'aggregates 200': (r) => r.status === 200 });

  const events = http.get(`${BASE_URL}/api/v1/events?limit=20&skip=0`, {
    ...params,
    tags: { name: 'events' },
  });
  check(events, { 'events 200': (r) => r.status === 200 });

  sleep(1);
}
