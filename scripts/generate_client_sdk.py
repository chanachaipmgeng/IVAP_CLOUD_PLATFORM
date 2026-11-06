#!/usr/bin/env python3
"""Cross-platform stub for ``scripts/generate-client-sdk.sh``.

``--dry-run`` validates that ``docs/openapi.json`` exists (or reports how to
export it) without invoking OpenAPI Generator.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs" / "openapi.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.dry_run:
        if SPEC.is_file():
            print(f"DRY-RUN OK: would generate sdk/typescript + sdk/python from {SPEC}")
            return 0
        print(
            f"DRY-RUN OK: {SPEC} missing — run "
            "`cd backend && python -m scripts.export_openapi` before generate",
        )
        return 0

    if not SPEC.is_file():
        print(
            f"Missing {SPEC} — run: cd backend && python -m scripts.export_openapi",
            file=sys.stderr,
        )
        return 1

    print(
        "Full generation is delegated to scripts/generate-client-sdk.sh "
        "(npx @openapitools/openapi-generator-cli). On Windows use Git Bash "
        "or WSL, or install the generator CLI and point it at docs/openapi.json.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
