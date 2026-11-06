#!/usr/bin/env python3
"""Fail CI when Python/npm dependencies use forbidden GPL-only / AGPL licenses.

Ultralytics AGPL-3.0 is an explicit package exception (see LICENSE and
``scripts/license-policy.json``). Other AGPL/GPL-only packages fail the gate.

Usage:
  python scripts/check_licenses.py            # full scan (needs pip-licenses + npm)
  python scripts/check_licenses.py --dry-run  # validate policy + paths only
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY_PATH = Path(__file__).resolve().parent / "license-policy.json"


def _load_policy() -> dict:
    return json.loads(POLICY_PATH.read_text(encoding="utf-8"))


def _normalize(license_name: str) -> str:
    return re.sub(r"\s+", " ", (license_name or "").strip())


def _is_forbidden(license_name: str, policy: dict, package: str) -> bool:
    text = _normalize(license_name)
    if not text or text.upper() in {"UNKNOWN", "UNLICENSED", "NONE"}:
        return False

    exceptions = policy.get("package_exceptions", {}).get(package, {})
    allowed_exc = {_normalize(x).lower() for x in exceptions.get("licenses", [])}
    if any(tok.lower() in text.lower() for tok in allowed_exc):
        return False

    # Dual-license / LGPL are not "GPL-only".
    dual = policy.get("allowed_dual_license_tokens", [])
    if any(tok.lower() in text.lower() for tok in dual):
        return False
    # Explicit OR with a permissive license (e.g. "MIT OR GPL-2.0").
    if re.search(r"\bOR\b", text, re.I) and not re.search(
        r"^\s*(GNU )?A?GPL", text, re.I
    ):
        return False

    for tok in policy.get("forbidden_license_tokens", []):
        if tok.lower() in text.lower():
            return True
    return False


def _dry_run(policy: dict) -> int:
    missing = []
    for rel in policy.get("python_requirement_files", []):
        if not (ROOT / rel).is_file():
            missing.append(rel)
    fe = policy.get("frontend_package_json")
    if fe and not (ROOT / fe).is_file():
        missing.append(fe)
    if missing:
        print(f"DRY-RUN FAIL: missing paths: {missing}", file=sys.stderr)
        return 1
    print(
        "DRY-RUN OK: policy loaded; "
        f"{len(policy.get('forbidden_license_tokens', []))} forbidden tokens; "
        f"exceptions={list(policy.get('package_exceptions', {}))}"
    )
    return 0


def _check_python(policy: dict) -> list[str]:
    """Scan installed packages via pip-licenses (API/dev env in CI)."""
    try:
        raw = subprocess.check_output(
            [sys.executable, "-m", "piplicenses", "--format=json", "--with-system"],
            text=True,
            cwd=ROOT,
        )
    except subprocess.CalledProcessError as exc:
        return [f"pip-licenses failed: {exc}"]

    findings: list[str] = []
    for row in json.loads(raw):
        name = row.get("Name") or row.get("name") or ""
        lic = row.get("License") or row.get("license") or ""
        if _is_forbidden(lic, policy, name.lower()):
            findings.append(f"python:{name} license={lic!r}")
    return findings


def _declared_worker_agpl_ok(policy: dict) -> list[str]:
    """Ensure ultralytics stays declared (and still excepted) in worker reqs."""
    findings: list[str] = []
    exceptions = set(policy.get("package_exceptions", {}))
    found: set[str] = set()
    for rel in policy.get("python_requirement_files", []):
        text = (ROOT / rel).read_text(encoding="utf-8")
        for pkg in exceptions:
            if re.search(rf"(?m)^\s*{re.escape(pkg)}\b", text):
                found.add(pkg)
    missing = exceptions - found
    if missing:
        findings.append(
            f"package_exceptions declared but not present in requirements: {sorted(missing)}"
        )
    return findings


def _check_npm(policy: dict) -> list[str]:
    fe_dir = (ROOT / policy["frontend_package_json"]).parent
    # license-checker --failOn exits non-zero; we parse JSON ourselves for exceptions.
    import shutil

    npx = shutil.which("npx")
    if not npx:
        return ["npx/license-checker not available"]
    try:
        raw = subprocess.check_output(
            [
                npx,
                "--yes",
                "license-checker@25.0.1",
                "--production",
                "--json",
                "--excludePrivatePackages",
            ],
            text=True,
            cwd=fe_dir,
            stderr=subprocess.STDOUT,
        )
    except subprocess.CalledProcessError as exc:
        return [f"license-checker failed: {exc.output or exc}"]

    # Output may include npm notice lines before JSON.
    start = raw.find("{")
    if start < 0:
        return ["license-checker produced no JSON"]
    data = json.loads(raw[start:])
    findings: list[str] = []
    for pkg_key, meta in data.items():
        # Keys look like "left-pad@1.0.0" or "@scope/name@version".
        name = pkg_key.rsplit("@", 1)[0] if "@" in pkg_key else pkg_key
        lic = meta.get("licenses", "")
        if isinstance(lic, list):
            lic = " OR ".join(str(x) for x in lic)
        if _is_forbidden(str(lic), policy, name.lower()):
            findings.append(f"npm:{pkg_key} license={lic!r}")
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate policy + paths only (no pip/npm scan)",
    )
    parser.add_argument(
        "--python-only",
        action="store_true",
        help="Skip npm license-checker",
    )
    parser.add_argument(
        "--npm-only",
        action="store_true",
        help="Skip pip-licenses",
    )
    args = parser.parse_args()
    policy = _load_policy()

    if args.dry_run:
        return _dry_run(policy)

    findings: list[str] = []
    findings.extend(_declared_worker_agpl_ok(policy))
    if not args.npm_only:
        findings.extend(_check_python(policy))
    if not args.python_only:
        findings.extend(_check_npm(policy))

    if findings:
        print("FORBIDDEN LICENSE FINDINGS:", file=sys.stderr)
        for line in findings:
            print(f"  - {line}", file=sys.stderr)
        print(
            "\nPolicy: GPL-only / AGPL fail. Ultralytics AGPL is the only documented "
            "exception (LICENSE). Dual-license OR LGPL packages are allowed.",
            file=sys.stderr,
        )
        return 1
    print("License check OK (no forbidden GPL-only/AGPL outside package_exceptions).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
