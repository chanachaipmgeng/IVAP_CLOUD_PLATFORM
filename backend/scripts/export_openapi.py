#!/usr/bin/env python3
"""Export the FastAPI OpenAPI schema to ``docs/openapi.json``.

Usage (from repo root or backend/):
  python -m scripts.export_openapi
  python -m scripts.export_openapi --dry-run
  python -m scripts.export_openapi --out ../docs/openapi.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# Allow ``python -m scripts.export_openapi`` from backend/
_BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

_DEFAULT_OUT = _BACKEND_ROOT.parent / "docs" / "openapi.json"

# Settings() requires these at import time; export only needs schema build.
_PLACEHOLDER_ENV = {
    "DATABASE_URL": "postgresql+asyncpg://export:export@localhost:5432/export",
    "SECRET_KEY": "openapi-export-placeholder-not-for-runtime",
    "REDIS_URL": "redis://localhost:6379/0",
    "RATELIMIT_STORAGE_URI": "memory://",
    "APP_NAME": "IVAP OpenAPI Export",
}


def _ensure_settings_env() -> None:
    for key, value in _PLACEHOLDER_ENV.items():
        os.environ.setdefault(key, value)


def build_schema() -> dict:
    _ensure_settings_env()
    from app.main import app

    return app.openapi()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=_DEFAULT_OUT,
        help=f"Output path (default: {_DEFAULT_OUT})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Build schema and print path/size stats without writing",
    )
    args = parser.parse_args()

    schema = build_schema()
    payload = json.dumps(schema, indent=2, ensure_ascii=False) + "\n"
    paths = len(schema.get("paths") or {})
    if args.dry_run:
        print(
            f"DRY-RUN OK: openapi={schema.get('openapi')!r} "
            f"title={schema.get('info', {}).get('title')!r} "
            f"paths={paths} bytes={len(payload.encode('utf-8'))} "
            f"would_write={args.out}"
        )
        return 0

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(payload, encoding="utf-8")
    print(f"Wrote {args.out} ({paths} paths, {len(payload.encode('utf-8'))} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
