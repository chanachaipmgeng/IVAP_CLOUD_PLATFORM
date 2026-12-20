#!/usr/bin/env python3
"""Heuristic CI guard: tenant-scoped selects should be company-scoped nearby.

Scans ``backend/app/services/*.py`` for SQLAlchemy ``select(Model…)`` /
``update(Model)`` / ``delete(Model)`` against known tenant models. A hit is OK
when the next ~25 lines mention ``company_id``, ``final_where``, or a known
filter helper (``apply_event_filters``), or the line has ``# noqa: company-id``.

Defense-in-depth on top of Postgres RLS. Exit 0 clean; exit 1 with offenders.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

TENANT_MODELS = frozenset(
    {
        "Camera",
        "Pipeline",
        "Event",
        "AIModel",
        "Location",
        "VideoRecording",
        "CompanySetting",
        "Dataset",
        "TrainingJob",
        "FaceIdentity",
        "IntegrationEndpoint",
        "IntegrationDelivery",
        "DataExportJob",
        "ApiKey",
        "AlarmRule",
        "NotificationChannel",
        "SavedView",
        "UsageDailyRollup",
        "ErasureRequest",
    }
)

# DatasetImage is always reached via dataset_id after a company-scoped Dataset load.
CHILD_TABLES_SKIP = frozenset({"DatasetImage"})

STMT_RE = re.compile(
    r"(?<![\w.])(?:select|update|delete)\s*\(\s*("
    + "|".join(sorted(TENANT_MODELS | CHILD_TABLES_SKIP))
    + r")\b",
)
NOQA_RE = re.compile(r"noqa:\s*company-id", re.IGNORECASE)
SCOPED_RE = re.compile(
    r"\bcompany_id\b|\bfinal_where\b|\bapply_event_filters\b|\bresolve_tenant_company_id\b"
)

ALLOWLIST_FILES = frozenset(
    {
        "superadmin_service.py",
        "retention_policy.py",
        "tenant_offboarding_service.py",
        "platform_model_health.py",
        "tenant_provision_service.py",
        "audit_service.py",
        "api_key_service.py",
        "auth_public_service.py",
        "event_consumer.py",
        "pipeline_health_service.py",
        "media_storage.py",
        "feature_flags.py",
        "mfa_policy_service.py",
        "token_revocation_service.py",
        "current_user_cache.py",
        "session_policy_service.py",
    }
)


def check_file(path: Path) -> list[str]:
    if path.name in ALLOWLIST_FILES:
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    offenders: list[str] = []
    for i, line in enumerate(lines):
        m = STMT_RE.search(line)
        if not m:
            continue
        model = m.group(1)
        if model in CHILD_TABLES_SKIP:
            continue
        if NOQA_RE.search(line):
            continue
        window = "\n".join(lines[i : i + 26])
        if not SCOPED_RE.search(window):
            offenders.append(f"{path}:{i + 1}: {line.strip()}")
    return offenders


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--services-dir",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "app" / "services",
    )
    args = parser.parse_args()
    services_dir: Path = args.services_dir
    if not services_dir.is_dir():
        print(f"services dir not found: {services_dir}", file=sys.stderr)
        return 2

    all_offenders: list[str] = []
    for path in sorted(services_dir.glob("*.py")):
        all_offenders.extend(check_file(path))

    if all_offenders:
        print("company_id heuristic: missing company_id near tenant query:")
        for row in all_offenders:
            print(f"  {row}")
        print(
            "\nAdd .where(... company_id ...) or mark intentional with "
            "# noqa: company-id",
            file=sys.stderr,
        )
        return 1

    n = len(list(services_dir.glob("*.py")))
    print(f"company_id heuristic OK ({n} service files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
