#!/usr/bin/env python3
"""Synthetic probe: /health (+ optional login) against a configurable base URL.

No production or customer URLs are hardcoded. Defaults target local compose.

Usage:
  python scripts/synthetic_probe.py
  IVAP_BASE_URL=http://127.0.0.1:8000 python scripts/synthetic_probe.py
  IVAP_PROBE_EMAIL=... IVAP_PROBE_PASSWORD=... python scripts/synthetic_probe.py --login

Exit 0 on success, 1 on failure (suitable for cron / compose healthcheck).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

DEFAULT_BASE = "http://127.0.0.1:8000"


def _get(url: str, timeout: float, headers: dict[str, str] | None = None) -> tuple[int, bytes]:
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, resp.read()


def _post_json(url: str, payload: dict, timeout: float) -> tuple[int, bytes]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, resp.read()


def probe_health(base: str, timeout: float) -> None:
    for path in ("/health", "/readyz"):
        url = base.rstrip("/") + path
        status, _ = _get(url, timeout)
        if status != 200:
            raise RuntimeError(f"{path} returned {status}")
        print(f"ok {path}")


def probe_login(base: str, timeout: float, email: str, password: str) -> None:
    url = base.rstrip("/") + "/api/v1/auth/login"
    status, body = _post_json(url, {"email": email, "password": password}, timeout)
    if status != 200:
        raise RuntimeError(f"login returned {status}: {body[:200]!r}")
    payload = json.loads(body)
    if not payload.get("access_token"):
        raise RuntimeError("login response missing access_token")
    print("ok login")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url",
        default=os.environ.get("IVAP_BASE_URL", DEFAULT_BASE),
        help=f"API base URL (default {DEFAULT_BASE} or IVAP_BASE_URL)",
    )
    parser.add_argument("--timeout", type=float, default=float(os.environ.get("IVAP_PROBE_TIMEOUT", "5")))
    parser.add_argument(
        "--login",
        action="store_true",
        help="Also POST /api/v1/auth/login (needs IVAP_PROBE_EMAIL / IVAP_PROBE_PASSWORD)",
    )
    args = parser.parse_args()

    try:
        probe_health(args.base_url, args.timeout)
        if args.login:
            email = os.environ.get("IVAP_PROBE_EMAIL", "")
            password = os.environ.get("IVAP_PROBE_PASSWORD", "")
            if not email or not password:
                raise RuntimeError("IVAP_PROBE_EMAIL and IVAP_PROBE_PASSWORD required for --login")
            probe_login(args.base_url, args.timeout, email, password)
    except (urllib.error.URLError, TimeoutError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
