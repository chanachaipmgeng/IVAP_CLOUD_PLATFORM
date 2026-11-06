"""Delete every media file a tenant owns on disk (offboarding / PDPA erasure).

Deleting the ``companies`` row cascades the database, but the blobs on the
media volumes are never touched by that cascade. This script closes the gap.

Safety:
  * dry-run by default — prints exactly what would be deleted and stops.
  * a real deletion requires ``--confirm <slug>`` matching the company's slug,
    so a fat-fingered id can never wipe the wrong tenant.
  * media-only: it never touches DB rows. (Purging the ``companies`` row is a
    separate step — ``audit_logs`` is append-only and RESTRICTs that delete, so
    it needs its own retention decision.)

Usage (inside the API container, which has app/ + the media volumes mounted):

    python -m scripts.offboard_tenant_media --company-id <uuid>            # dry-run
    python -m scripts.offboard_tenant_media --slug acme                    # dry-run
    python -m scripts.offboard_tenant_media --slug acme --confirm acme     # delete
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.models  # noqa: F401 — register mappers
from app.core.config import get_settings
from app.models.tenant import Company
from app.services import tenant_offboarding_service


def _fmt_bytes(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{n} B"


async def _resolve_company(
    session: AsyncSession, *, company_id: str | None, slug: str | None
) -> Company:
    if company_id:
        try:
            cid = UUID(company_id)
        except ValueError:
            print(f"ERROR: '{company_id}' is not a valid UUID", file=sys.stderr)
            sys.exit(2)
        company = (
            await session.execute(select(Company).where(Company.id == cid))
        ).scalar_one_or_none()
    else:
        company = (
            await session.execute(select(Company).where(Company.slug == slug))
        ).scalar_one_or_none()
    if company is None:
        print("ERROR: company not found", file=sys.stderr)
        sys.exit(2)
    return company


async def _run(args: argparse.Namespace) -> None:
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    session_factory = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )

    try:
        async with session_factory() as session:
            company = await _resolve_company(
                session, company_id=args.company_id, slug=args.slug
            )
            do_delete = args.confirm is not None

            # A real deletion demands the slug typed back — refuse a mismatch.
            if do_delete and args.confirm != company.slug:
                print(
                    f"ERROR: --confirm '{args.confirm}' does not match company slug "
                    f"'{company.slug}'. Aborting.",
                    file=sys.stderr,
                )
                sys.exit(3)

            report = await tenant_offboarding_service.purge_tenant_media(
                session, company.id, dry_run=not do_delete
            )
            if do_delete:
                await session.commit()

            mode = "DELETED" if do_delete else "DRY-RUN (nothing deleted)"
            print(f"\nTenant: {company.name} ({company.slug})  id={company.id}")
            print(f"Mode:   {mode}")
            print(
                f"Files:  {report['total_files']}   Size: {_fmt_bytes(report['total_bytes'])}"
            )
            if report["counts"]:
                print("By category:")
                for cat, n in sorted(report["counts"].items()):
                    print(f"  {cat:<16} {n}")
            else:
                print("  (no media on disk for this tenant)")
            if not do_delete and report["total_files"]:
                print(
                    f"\nTo delete, re-run with:  --confirm {company.slug}",
                    file=sys.stderr,
                )
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--company-id", help="tenant UUID")
    target.add_argument("--slug", help="tenant slug")
    parser.add_argument(
        "--confirm",
        metavar="SLUG",
        help="type the company slug to actually delete (omit for a dry-run)",
    )
    asyncio.run(_run(parser.parse_args()))


if __name__ == "__main__":
    main()
