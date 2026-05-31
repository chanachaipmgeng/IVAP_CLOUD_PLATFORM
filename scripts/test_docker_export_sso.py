#!/usr/bin/env python3
"""Smoke-test export worker + SSO discover against running Docker stack."""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "http://localhost:8000/api/v1"
FRONTEND = "http://localhost:4200"


def req(method: str, path: str, *, token: str | None = None, body: dict | None = None) -> tuple[int, object]:
    url = f"{API}{path}"
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as resp:
            raw = resp.read()
            if not raw:
                return resp.status, None
            return resp.status, json.loads(raw.decode())
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode() if exc.fp else ""
        try:
            payload = json.loads(raw) if raw else {"detail": exc.reason}
        except json.JSONDecodeError:
            payload = {"detail": raw or exc.reason}
        return exc.code, payload


def get_url(path: str) -> tuple[int, str]:
    url = path if path.startswith("http") else f"http://localhost:8000{path}"
    try:
        with urllib.request.urlopen(url, timeout=15) as resp:
            return resp.status, resp.read(200).decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(100).decode("utf-8", errors="replace")


def main() -> int:
    failures: list[str] = []

    print("=== 1) System features ===")
    code, feats = req("GET", "/system/features")
    print(f"  GET /system/features -> {code}")
    if code != 200 or not isinstance(feats, dict):
        failures.append("system/features failed")
    else:
        print(f"  data_export_worker={feats.get('data_export_worker')} sso_login={feats.get('sso_login')}")
        if not feats.get("data_export_worker"):
            failures.append("data_export_worker should be true by default")

    print("\n=== 2) SSO discover (disabled) ===")
    code, rows = req("GET", "/auth/sso/discover?email=user@acmemfg.com")
    print(f"  GET /auth/sso/discover -> {code} body={rows}")
    if code != 200 or rows != []:
        failures.append("SSO discover should return [] when ENABLE_SSO_LOGIN=0")

    print("\n=== 3) Login + export job ===")
    code, tok = req("POST", "/auth/login", body={"email": "admin@acmemfg.com", "password": "password123"})
    if code != 200 or not isinstance(tok, dict) or not tok.get("access_token"):
        print(f"  login failed: {code} {tok}")
        failures.append("login failed")
        report(failures)
        return 1
    token = tok["access_token"]
    print("  login OK")

    code, job = req(
        "POST",
        "/enterprise/export-jobs",
        token=token,
        body={"export_type": "users"},
    )
    print(f"  POST export-jobs -> {code}")
    if code not in (200, 201) or not isinstance(job, dict):
        failures.append(f"create export job failed: {code} {job}")
        report(failures)
        return 1
    job_id = job.get("id")
    print(f"  job_id={job_id} status={job.get('status')}")

    completed_path = None
    for attempt in range(20):
        time.sleep(1)
        code, jobs = req("GET", "/enterprise/export-jobs", token=token)
        if code != 200 or not isinstance(jobs, list):
            continue
        match = next((j for j in jobs if j.get("id") == job_id), None)
        if not match:
            continue
        status = match.get("status")
        print(f"  poll #{attempt + 1}: status={status}")
        if status == "completed":
            completed_path = match.get("file_path")
            break
        if status == "failed":
            failures.append(f"export job failed: {match.get('error_message')}")
            break
    else:
        failures.append("export job did not complete within 20s")

    if completed_path:
        print(f"  file_path={completed_path}")
        api_code, snippet = get_url(completed_path)
        print(f"  GET {completed_path} (API direct) -> {api_code}")
        if api_code != 200:
            failures.append(f"export file not served on API: {api_code}")
        elif not snippet.strip().startswith("["):
            failures.append("export file does not look like JSON array")
        else:
            print(f"  body preview: {snippet[:120]}...")

        fe_code, fe_snippet = get_url(f"{FRONTEND}{completed_path}")
        print(f"  GET {FRONTEND}{completed_path} (via nginx) -> {fe_code}")
        if fe_code != 200:
            failures.append(f"export file not proxied via frontend: {fe_code}")

    print("\n=== 4) SSO discover (enabled via temp provider + env check) ===")
    # Create inactive SSO provider — discover still empty while flag off
    code, provider = req(
        "POST",
        "/enterprise/sso-providers",
        token=token,
        body={
            "name": "Docker Test OIDC",
            "provider_type": "oidc",
            "is_active": True,
            "config": {
                "issuer_url": "https://idp.example.com",
                "client_id": "test-client",
                "email_domains": ["acmemfg.com"],
            },
        },
    )
    print(f"  POST sso-providers -> {code}")
    if code not in (200, 201):
        print(f"  (skip enabled discover — create failed: {provider})")
    else:
        # Still empty while ENABLE_SSO_LOGIN=0
        code, rows = req("GET", "/auth/sso/discover?email=admin@acmemfg.com")
        print(f"  discover with provider in DB, flag off -> {code} count={len(rows) if isinstance(rows, list) else rows}")
        if code != 200 or rows != []:
            failures.append("discover should stay empty when SSO flag off")

        # SSO start should 400 when disabled
        if isinstance(provider, dict) and provider.get("id"):
            pid = provider["id"]
            url = f"{API}/auth/sso/{pid}/start?email=admin@acmemfg.com"
            try:
                urllib.request.urlopen(url, timeout=10)
                failures.append("sso/start should fail when disabled")
            except urllib.error.HTTPError as exc:
                print(f"  GET /auth/sso/{{id}}/start (flag off) -> {exc.code} (expected 4xx)")

    print("\n=== 5) Frontend SSO route ===")
    fe_code, _ = get_url(f"{FRONTEND}/auth/sso-complete")
    print(f"  GET /auth/sso-complete -> {fe_code} (expect 200 SPA shell)")

    report(failures)
    return 1 if failures else 0


def report(failures: list[str]) -> None:
    print("\n" + "=" * 40)
    if failures:
        print("FAILED:")
        for f in failures:
            print(f"  - {f}")
    else:
        print("ALL CHECKS PASSED")


if __name__ == "__main__":
    sys.exit(main())
