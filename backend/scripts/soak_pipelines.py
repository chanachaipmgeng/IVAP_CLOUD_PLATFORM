"""Multi-stream soak — poll pipeline health / FPS for capacity proof (A2.3 / g-24h).

Run against a deployed stack with N pipelines already **running** (start them via
preset/UI first). This script does not create cameras — it measures stability.

Examples:
  # Quick capacity check (4–8 cams @ target fps) — 10 minutes
  python -m scripts.soak_pipelines --url http://localhost:8000 \\
    --email admin@acmemfg.com --password password123 \\
    --min-pipelines 4 --min-fps 1 --duration 600

  # Overnight soak (g-24h) — 24h, write JSON report
  python -m scripts.soak_pipelines --url https://staging.example.com \\
    --email … --password … --duration 86400 --report /tmp/soak-24h.json

  # Dry-run: login + list running pipelines, no duration loop
  python -m scripts.soak_pipelines --url http://localhost:8000 \\
    --email admin@acmemfg.com --password password123 --dry-run
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from typing import Any

import httpx


def _log(level: str, msg: str) -> None:
    colors = {"INFO": "94", "PASS": "92", "FAIL": "91", "WARN": "93"}
    c = colors.get(level, "0")
    print(f"[\033[{c}m{level}\033[0m] {msg}")


def login(base_url: str, email: str, password: str) -> str:
    r = httpx.post(
        f"{base_url}/api/v1/auth/login",
        json={"email": email, "password": password},
        timeout=20.0,
    )
    if r.status_code != 200:
        _log("FAIL", f"login {r.status_code}: {r.text[:200]}")
        sys.exit(1)
    token = r.json().get("access_token")
    if not token:
        _log("FAIL", "no access_token")
        sys.exit(1)
    return token


def list_running_pipelines(base_url: str, headers: dict[str, str]) -> list[dict[str, Any]]:
    r = httpx.get(f"{base_url}/api/v1/pipelines", headers=headers, timeout=30.0)
    if r.status_code != 200:
        _log("FAIL", f"list pipelines {r.status_code}: {r.text[:200]}")
        sys.exit(1)
    rows = r.json()
    if isinstance(rows, dict):
        rows = rows.get("items") or rows.get("pipelines") or []
    return [p for p in rows if str(p.get("status") or "").lower() in ("running", "starting")]


def pipeline_health(
    base_url: str, headers: dict[str, str], pipeline_id: str
) -> dict[str, Any]:
    r = httpx.get(
        f"{base_url}/api/v1/pipelines/{pipeline_id}/health",
        headers=headers,
        timeout=15.0,
    )
    if r.status_code != 200:
        return {"ok": False, "status_code": r.status_code, "error": r.text[:120]}
    data = r.json()
    data["ok"] = True
    return data


def evaluate_sample(
    samples: list[dict[str, Any]],
    *,
    min_fps: float,
    require_heartbeat: bool,
) -> list[str]:
    """Return list of failure reasons for one poll round."""
    failures: list[str] = []
    for s in samples:
        pid = s.get("pipeline_id", "?")
        if not s.get("ok"):
            failures.append(f"{pid}: health HTTP {s.get('status_code')}")
            continue
        db_status = str(s.get("db_status") or s.get("status") or "").lower()
        if db_status not in ("running", "starting"):
            failures.append(f"{pid}: db_status={db_status!r}")
        if require_heartbeat and not s.get("worker_heartbeat"):
            failures.append(f"{pid}: no worker_heartbeat")
        fps = s.get("fps")
        if fps is None:
            fps = s.get("pipeline_fps")
        if fps is not None:
            try:
                if float(fps) < min_fps:
                    failures.append(f"{pid}: fps={fps} < {min_fps}")
            except (TypeError, ValueError):
                failures.append(f"{pid}: bad fps={fps!r}")
    return failures


def main() -> int:
    p = argparse.ArgumentParser(description="Multi-stream pipeline soak / capacity check")
    p.add_argument("--url", default="http://localhost:8000")
    p.add_argument("--email", required=True)
    p.add_argument("--password", required=True)
    p.add_argument("--duration", type=int, default=600, help="seconds (default 10m)")
    p.add_argument("--interval", type=int, default=30, help="poll interval seconds")
    p.add_argument("--min-pipelines", type=int, default=4)
    p.add_argument("--min-fps", type=float, default=1.0)
    p.add_argument("--pipeline-id", action="append", default=[], help="limit to these ids")
    p.add_argument("--no-heartbeat-required", action="store_true")
    p.add_argument("--max-fail-rounds", type=int, default=3, help="consecutive bad polls before exit 2")
    p.add_argument("--report", default="", help="write JSON report path")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    base = args.url.rstrip("/")
    token = login(base, args.email, args.password)
    headers = {"Authorization": f"Bearer {token}"}

    running = list_running_pipelines(base, headers)
    if args.pipeline_id:
        want = set(args.pipeline_id)
        running = [p for p in running if str(p.get("id")) in want]

    ids = [str(p["id"]) for p in running if p.get("id")]
    _log("INFO", f"running/starting pipelines: {len(ids)}")
    for i in ids:
        _log("INFO", f"  - {i}")

    if len(ids) < args.min_pipelines:
        _log(
            "FAIL",
            f"need >= {args.min_pipelines} running pipelines (have {len(ids)}). "
            "Start cameras/pipelines first (A2.3).",
        )
        return 1

    if args.dry_run:
        _log("PASS", f"dry-run OK — {len(ids)} pipelines ready for soak")
        return 0

    started = time.monotonic()
    deadline = started + max(1, args.duration)
    fail_streak = 0
    rounds: list[dict[str, Any]] = []
    require_hb = not args.no_heartbeat_required

    while time.monotonic() < deadline:
        samples: list[dict[str, Any]] = []
        for pid in ids:
            h = pipeline_health(base, headers, pid)
            h["pipeline_id"] = pid
            samples.append(h)
        failures = evaluate_sample(
            samples, min_fps=args.min_fps, require_heartbeat=require_hb
        )
        elapsed = int(time.monotonic() - started)
        if failures:
            fail_streak += 1
            _log("WARN", f"t+{elapsed}s fail_streak={fail_streak}: {'; '.join(failures)}")
        else:
            fail_streak = 0
            _log("PASS", f"t+{elapsed}s all {len(ids)} pipelines healthy")
        rounds.append(
            {
                "t": elapsed,
                "failures": failures,
                "samples": [
                    {
                        "pipeline_id": s.get("pipeline_id"),
                        "ok": s.get("ok"),
                        "db_status": s.get("db_status") or s.get("status"),
                        "worker_heartbeat": s.get("worker_heartbeat"),
                        "fps": s.get("fps") or s.get("pipeline_fps"),
                    }
                    for s in samples
                ],
            }
        )
        if fail_streak >= args.max_fail_rounds:
            _log("FAIL", f"abort after {fail_streak} consecutive bad rounds")
            _write_report(args.report, ids, rounds, ok=False)
            return 2
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(args.interval, remaining))

    _log("PASS", f"soak complete — {len(ids)} pipelines for {args.duration}s")
    _write_report(args.report, ids, rounds, ok=True)
    return 0


def _write_report(path: str, ids: list[str], rounds: list[dict[str, Any]], *, ok: bool) -> None:
    if not path:
        return
    payload = {
        "ok": ok,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "pipeline_ids": ids,
        "rounds": rounds,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    _log("INFO", f"wrote report {path}")


if __name__ == "__main__":
    raise SystemExit(main())
