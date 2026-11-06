"""Copy existing local media blobs into the S3-compatible bucket (one-time
migration when switching MEDIA_STORAGE_BACKEND local → s3).

Idempotent and non-destructive: it uploads, it never deletes local files. Run it
while still serving from local, flip MEDIA_STORAGE_BACKEND=s3 once it's caught up,
then re-run to catch anything written in between.

Usage (inside the API container, which has the media volumes mounted):

    python -m scripts.migrate_media_to_s3                  # dry-run (default)
    python -m scripts.migrate_media_to_s3 --confirm        # upload
    python -m scripts.migrate_media_to_s3 --category clips --confirm
"""

from __future__ import annotations

import argparse
import os
import sys

from app.core.config import get_settings
from app.services.media_storage import CATEGORIES, StoredObject
from app.utils.runtime_paths import resolve_writable_dir


def _fmt_bytes(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{n} B"


def _s3_client():
    import boto3

    s = get_settings()
    kwargs: dict[str, str] = {}
    if s.MEDIA_S3_ENDPOINT.strip():
        kwargs["endpoint_url"] = s.MEDIA_S3_ENDPOINT.strip()
    region = os.environ.get(
        "AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
    )
    return boto3.client("s3", region_name=region, **kwargs)


def _iter_files(directory: str):
    """Yield (relative_name, absolute_path) for flat files under a category dir."""
    if not os.path.isdir(directory):
        return
    for name in os.listdir(directory):
        path = os.path.join(directory, name)
        if os.path.isfile(path):
            yield name, path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm", action="store_true", help="actually upload (default: dry-run)"
    )
    parser.add_argument("--category", help="limit to one category (default: all)")
    args = parser.parse_args()

    settings = get_settings()
    if not settings.MEDIA_S3_BUCKET.strip():
        print("ERROR: MEDIA_S3_BUCKET is not configured", file=sys.stderr)
        sys.exit(2)

    categories = [args.category] if args.category else list(CATEGORIES)
    for c in categories:
        if c not in CATEGORIES:
            print(
                f"ERROR: unknown category {c!r} (known: {', '.join(CATEGORIES)})",
                file=sys.stderr,
            )
            sys.exit(2)

    client = _s3_client() if args.confirm else None
    bucket = settings.MEDIA_S3_BUCKET.strip()

    grand_files = grand_bytes = 0
    for category in categories:
        env_var, _ = CATEGORIES[category]
        directory = resolve_writable_dir(env_var)
        n = total = 0
        for name, path in _iter_files(directory):
            key = StoredObject(category, name).s3_key
            size = os.path.getsize(path)
            n += 1
            total += size
            if args.confirm:
                client.upload_file(path, bucket, key)
        grand_files += n
        grand_bytes += total
        print(
            f"  {category:<16} {n:>6} files  {_fmt_bytes(total):>10}  -> s3://{bucket}/{StoredObject(category, '').s3_key.rstrip('/')}/"
        )

    mode = "UPLOADED" if args.confirm else "DRY-RUN (nothing uploaded)"
    print(f"\nMode:  {mode}")
    print(f"Total: {grand_files} files, {_fmt_bytes(grand_bytes)}")
    if not args.confirm and grand_files:
        print("\nRe-run with --confirm to upload.", file=sys.stderr)


if __name__ == "__main__":
    main()
