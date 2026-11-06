/**
 * k6 smoke scenarios for local compose / staging.
 *
 * Defaults to http://127.0.0.1:8000 — no production URLs hardcoded.
 *
 *   BASE_URL=http://127.0.0.1:8000 \
 *   SMOKE_EMAIL=admin@acmemfg.com SMOKE_PASSWORD=password123 \
 *   k6 run loadtest/smoke.js
 *
 * Scenarios: login, events list, dashboard aggregates.
 * Thresholds fail the run if p95 or error rate exceeds smoke budgets.
 */

import http from "k6/http";
import { check, group, sleep } from "k6";
import { Rate } from "k6/metrics";

const BASE_URL = __ENV.BASE_URL || "http://127.0.0.1:8000";
const EMAIL = __ENV.SMOKE_EMAIL || "admin@acmemfg.com";
const PASSWORD = __ENV.SMOKE_PASSWORD || "password123";

const loginFail = new Rate("login_fail");
const eventsFail = new Rate("events_fail");
const dashboardFail = new Rate("dashboard_fail");

export const options = {
  scenarios: {
    smoke: {
      executor: "constant-vus",
      vus: Number(__ENV.VUS || 2),
      duration: __ENV.DURATION || "30s",
      gracefulStop: "5s",
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.05"],
    http_req_duration: ["p(95)<1500"],
    login_fail: ["rate<0.05"],
    events_fail: ["rate<0.05"],
    dashboard_fail: ["rate<0.05"],
  },
};

function authHeaders(token) {
  return {
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: "application/json",
    },
  };
}

export default function () {
  let token = "";

  group("login", () => {
    const res = http.post(
      `${BASE_URL}/api/v1/auth/login`,
      JSON.stringify({ email: EMAIL, password: PASSWORD }),
      { headers: { "Content-Type": "application/json", Accept: "application/json" } },
    );
    const ok = check(res, {
      "login status 200": (r) => r.status === 200,
      "login has access_token": (r) => {
        try {
          return Boolean(r.json("access_token"));
        } catch (_) {
          return false;
        }
      },
    });
    loginFail.add(!ok);
    if (ok) {
      token = res.json("access_token");
    }
  });

  if (!token) {
    sleep(1);
    return;
  }

  group("events list", () => {
    const res = http.get(`${BASE_URL}/api/v1/events?limit=20`, authHeaders(token));
    const ok = check(res, {
      "events status 200": (r) => r.status === 200,
    });
    eventsFail.add(!ok);
  });

  group("dashboard aggregates", () => {
    const res = http.get(
      `${BASE_URL}/api/v1/dashboard/aggregates?days=7`,
      authHeaders(token),
    );
    const ok = check(res, {
      "dashboard status 200": (r) => r.status === 200,
    });
    dashboardFail.add(!ok);
  });

  sleep(1);
}

export function handleSummary(data) {
  return {
    stdout: textSummary(data, { indent: " ", enableColors: false }),
  };
}

function textSummary(data, _opts) {
  const m = data.metrics || {};
  const lines = ["k6 smoke summary", `  base_url=${BASE_URL}`];
  for (const key of ["http_req_duration", "http_req_failed", "login_fail", "events_fail", "dashboard_fail"]) {
    if (m[key]) {
      lines.push(`  ${key}: ${JSON.stringify(m[key].values || m[key])}`);
    }
  }
  return lines.join("\n") + "\n";
}
