"""Chaos helpers for pipeline auto-resume (RTSP drop / Redis blip / heartbeat loss).

Ops proof for checklist P2 / ops-go-live C2: after a fault, pipelines recover
within N seconds via ``pipeline_health_service`` auto-resume.

Modes:
  dry-run         — login, list running pipelines, print Redis heartbeat keys
  heartbeat-drop  — DELETE Redis ``ai_vision:pipeline_heartbeat:{id}`` then wait
                    for a new heartbeat (worker republish) or task re-enqueue
  redis-restart   — ``docker compose restart redis`` then wait for heartbeats
                    (requires compose project on this host)

Examples:
  python -m scripts.chaos_auto_resume --url http://localhost:8000 \\
    --email admin@acmemfg.com --password password123 --mode dry-run

  REDIS_URL=redis://localhost:6379/0 python -m scripts.chaos_auto_resume \\
    --url http://localhost:8000 --email … --password … \\
    --mode heartbeat-drop --timeout 180

  python -m scripts.chaos_auto_resume --mode redis-restart --timeout 180 \\
    --url http://localhost:8000 --email … --password …
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from typing import Any

import httpx

HEARTBEAT_KEY = "ai_vision:pipeline_heartbeat:{pid}"
TASK_QUEUE_KEY = "ai_vision:task_queue"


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


def list_running(base_url: str, headers: dict[str, str]) -> list[dict[str, Any]]:
    r = httpx.get(f"{base_url}/api/v1/pipelines", headers=headers, timeout=30.0)
    if r.status_code != 200:
        _log("FAIL", f"list pipelines {r.status_code}")
        sys.exit(1)
    rows = r.json()
    if isinstance(rows, dict):
        rows = rows.get("items") or rows.get("pipelines") or []
    return [
        p
        for p in rows
        if str(p.get("status") or "").lower() in ("running", "starting")
    ]


def health(base_url: str, headers: dict[str, str], pid: str) -> dict[str, Any]:
    r = httpx.get(
        f"{base_url}/api/v1/pipelines/{pid}/health",
        headers=headers,
        timeout=15.0,
    )
    if r.status_code != 200:
        return {"ok": False, "worker_heartbeat": False}
    data = r.json()
    data["ok"] = True
    return data


def _redis_client():
    import redis

    url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    return redis.from_url(url, decode_responses=True)


def drop_heartbeat(pid: str) -> None:
    client = _redis_client()
    key = HEARTBEAT_KEY.format(pid=pid)
    n = client.delete(key)
    _log("INFO", f"deleted heartbeat key {key} (n={n})")


def wait_for_recovery(
    base_url: str,
    headers: dict[str, str],
    pid: str,
    *,
    timeout: int,
    poll: int = 5,
) -> bool:
    """True when health shows worker_heartbeat again (or db_status running with hb)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        h = health(base_url, headers, pid)
        hb = bool(h.get("worker_heartbeat"))
        status = str(h.get("db_status") or h.get("status") or "")
        _log("INFO", f"poll {pid}: status={status} heartbeat={hb}")
        if hb and status.lower() in ("running", "starting"):
            return True
        time.sleep(poll)
    return False


def redis_restart(compose_file: str) -> None:
    cmd = ["docker", "compose"]
    if compose_file:
        cmd.extend(["-f", compose_file])
    cmd.extend(["restart", "redis"])
    _log("INFO", "running: " + " ".join(cmd))
    subprocess.check_call(cmd)


def main() -> int:
    p = argparse.ArgumentParser(description="Chaos: pipeline auto-resume proof")
    p.add_argument("--url", default="http://localhost:8000")
    p.add_argument("--email", required=True)
    p.add_argument("--password", required=True)
    p.add_argument(
        "--mode",
        choices=("dry-run", "heartbeat-drop", "redis-restart"),
        default="dry-run",
    )
    p.add_argument("--pipeline-id", default="", help="target pipeline (default: first running)")
    p.add_argument("--timeout", type=int, default=180)
    p.add_argument("--compose-file", default="docker-compose.yml")
    args = p.parse_args()

    base = args.url.rstrip("/")
    token = login(base, args.email, args.password)
    headers = {"Authorization": f"Bearer {token}"}
    running = list_running(base, headers)
    if not running:
        _log("FAIL", "no running/starting pipelines — start one first")
        return 1

    if args.pipeline_id:
        target = next((x for x in running if str(x.get("id")) == args.pipeline_id), None)
        if target is None:
            _log("FAIL", f"pipeline {args.pipeline_id} not in running set")
            return 1
    else:
        target = running[0]
    pid = str(target["id"])
    _log("INFO", f"target pipeline={pid} status={target.get('status')}")

    if args.mode == "dry-run":
        h = health(base, headers, pid)
        _log(
            "PASS" if h.get("worker_heartbeat") else "WARN",
            f"dry-run health heartbeat={h.get('worker_heartbeat')} db={h.get('db_status') or h.get('status')}",
        )
        try:
            client = _redis_client()
            key = HEARTBEAT_KEY.format(pid=pid)
            raw = client.get(key)
            _log("INFO", f"redis {key} present={bool(raw)}")
        except Exception as e:
            _log("WARN", f"redis inspect skipped: {e}")
        _log("INFO", "RTSP drop (manual): block camera URL / stop MediaMTX, watch PipelineReconnectStorm + auto-resume")
        return 0 if h.get("ok") else 1

    if args.mode == "redis-restart":
        redis_restart(args.compose_file)
        # After Redis restart, heartbeats are gone until workers rewrite them.
        ok = wait_for_recovery(base, headers, pid, timeout=args.timeout)
        if ok:
            _log("PASS", f"recovered after redis-restart within {args.timeout}s")
            return 0
        _log("FAIL", f"no heartbeat within {args.timeout}s after redis-restart")
        return 2

    # heartbeat-drop
    try:
        drop_heartbeat(pid)
    except Exception as e:
        _log("FAIL", f"redis delete failed: {e}")
        return 1

    # Grace period is typically 120s — wait a bit longer than grace for resume.
    ok = wait_for_recovery(base, headers, pid, timeout=args.timeout)
    if ok:
        _log("PASS", f"heartbeat restored / auto-resume within {args.timeout}s")
        return 0
    _log(
        "FAIL",
        f"no recovery within {args.timeout}s — check ENABLE_PIPELINE_AUTO_RESUME "
        f"and PIPELINE_RESUME_GRACE_SECONDS (default 120)",
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
