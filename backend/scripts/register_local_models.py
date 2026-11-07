"""Register local ``models/*.pt`` weights into the model registry (file:// URIs).

Hashes each weight, writes ``file://`` storage URIs, and upserts
``ai_model_versions`` via the registry service — no live S3/MLflow required.

From ``backend/``:

  python -m scripts.register_local_models
  python -m scripts.register_local_models --models-dir D:\\Backup\\models --dry-run
  python -m scripts.register_local_models --company-slug acme-mfg --activate

Docker:

  docker compose exec api python -m scripts.register_local_models
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import os
import sys
from pathlib import Path
from uuid import UUID

# Ensure ``app`` imports resolve when run as ``python -m scripts....``
_BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))


def _sha256_file(path: Path, *, chunk_size: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def _repo_models_dir() -> Path:
    return (Path(__file__).resolve().parents[2] / "models").resolve()


def resolve_models_dir(cli: str | None) -> Path:
    if cli:
        return Path(cli).expanduser().resolve()
    env = os.environ.get("MODELS_DIR", "").strip()
    if env and Path(env).is_dir():
        return Path(env).expanduser().resolve()
    return _repo_models_dir()


def discover_weights(models_dir: Path) -> list[Path]:
    if not models_dir.is_dir():
        return []
    out: list[Path] = []
    for p in sorted(models_dir.iterdir()):
        if p.is_file() and p.suffix.lower() in (".pt", ".pth"):
            out.append(p)
    return out


def container_file_path(models_dir: Path, weight: Path) -> str:
    """Prefer the Docker mount path when the file lives under MODELS_DIR / models/."""
    try:
        weight.relative_to(models_dir)
        return f"/app/models_store/{weight.name}"
    except ValueError:
        return str(weight.resolve())


async def _resolve_company_id(db, *, company_id: UUID | None, company_slug: str | None):
    from sqlalchemy import select

    from app.models.tenant import Company

    if company_id is not None:
        return company_id
    if company_slug:
        row = (
            await db.execute(select(Company).where(Company.slug == company_slug))
        ).scalar_one_or_none()
        if row is None:
            raise SystemExit(f"Company slug not found: {company_slug}")
        return row.id
    # Prefer first non-platform company; fall back to any.
    row = (
        await db.execute(select(Company).order_by(Company.created_at.asc()).limit(1))
    ).scalar_one_or_none()
    if row is None:
        raise SystemExit("No companies in DB — seed first (scripts.seed_mockup)")
    return row.id


async def run(args: argparse.Namespace) -> int:
    from sqlalchemy.ext.asyncio import (
        AsyncSession,
        async_sessionmaker,
        create_async_engine,
    )

    from app.core.config import get_settings
    from app.schemas.model_registry_schema import ModelRegistryRegisterRequest
    from app.services import model_registry_service
    from app.services.model_registry_service import path_to_file_uri

    models_dir = resolve_models_dir(args.models_dir)
    weights = discover_weights(models_dir)
    if not weights:
        print(f"[warn] no .pt/.pth under {models_dir}", file=sys.stderr)
        return 1

    print(f"[info] models_dir={models_dir} count={len(weights)}")
    if args.dry_run:
        for w in weights:
            digest = _sha256_file(w)
            uri = path_to_file_uri(str(w))
            print(f"[dry-run] {w.name} sha256={digest[:12]}… uri={uri}")
        return 0

    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
    Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    registered = 0
    async with Session() as db:
        cid = await _resolve_company_id(
            db, company_id=args.company_id, company_slug=args.company_slug
        )
        print(f"[info] company_id={cid}")
        for w in weights:
            digest = _sha256_file(w)
            runtime_path = container_file_path(models_dir, w)
            body = ModelRegistryRegisterRequest(
                name=w.stem,
                version=args.version,
                file_path=runtime_path,
                storage_uri=path_to_file_uri(str(w)),
                sha256=digest,
                source="bootstrap",
                activate=bool(args.activate),
                model_type=args.model_type,
            )
            entry = await model_registry_service.register_weight(
                db, cid, body, created_by_user_id=None, actor=None
            )
            registered += 1
            print(
                f"[ok] {entry.name}@{entry.version} id={entry.id} "
                f"sha256={entry.sha256} uri={entry.storage_uri}"
            )
        await db.commit()

    await engine.dispose()
    print(f"[done] registered={registered}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--models-dir",
        default=None,
        help="Directory of .pt weights (default: MODELS_DIR or repo models/)",
    )
    parser.add_argument("--company-id", type=UUID, default=None)
    parser.add_argument("--company-slug", default=None)
    parser.add_argument("--version", default="local", help="version_label to stamp")
    parser.add_argument("--model-type", default="yolov8")
    parser.add_argument(
        "--activate",
        action="store_true",
        help="Mark each registered version current on its AIModel",
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(run(args)))


if __name__ == "__main__":
    main()
