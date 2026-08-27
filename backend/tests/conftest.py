import asyncio
import os
import sys
import tempfile
from collections.abc import AsyncGenerator
from pathlib import Path
from unittest.mock import MagicMock
from uuid import uuid4

# Writable media dirs before app.main import (CI has no /app volume).
_pytest_media_root = Path(tempfile.mkdtemp(prefix="ai_vision_pytest_"))
for _subdir in (
    "snapshots",
    "clips",
    "playground",
    "floor_plans",
    "camera_previews",
    "camera_streams",
    "model_artifacts",
    "models_store",
    "datasets",
    "company_logos",
):
    (_pytest_media_root / _subdir).mkdir(parents=True, exist_ok=True)
os.environ.setdefault("SNAPSHOTS_DIR", str(_pytest_media_root / "snapshots"))
os.environ.setdefault("CLIPS_DIR", str(_pytest_media_root / "clips"))
os.environ.setdefault("PLAYGROUND_DIR", str(_pytest_media_root / "playground"))
os.environ.setdefault("FLOOR_PLAN_DIR", str(_pytest_media_root / "floor_plans"))
os.environ.setdefault("CAMERA_PREVIEW_DIR", str(_pytest_media_root / "camera_previews"))
os.environ.setdefault("CAMERA_STREAMS_DIR", str(_pytest_media_root / "camera_streams"))
os.environ.setdefault("MODEL_ARTIFACTS_DIR", str(_pytest_media_root / "model_artifacts"))
os.environ.setdefault("MODELS_DIR", str(_pytest_media_root / "models_store"))
os.environ.setdefault("DATASETS_DIR", str(_pytest_media_root / "datasets"))
os.environ.setdefault("COMPANY_LOGO_DIR", str(_pytest_media_root / "company_logos"))
# Keep the rate limiter in-process during tests (no live Redis to share counters).
os.environ.setdefault("RATELIMIT_STORAGE_URI", "memory://")

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy import event

# ---------------------------------------------------------------------------
# Mock heavy optional dependencies before any app code is imported
# ---------------------------------------------------------------------------
_ultralytics_mock = MagicMock()
sys.modules.setdefault("ultralytics", _ultralytics_mock)

try:
    import torch  # noqa: F401
except (ImportError, AttributeError):
    _torch_mock = MagicMock()
    _torch_mock.__version__ = "2.0.0"

    class _Tensor:
        pass

    _torch_mock.Tensor = _Tensor
    sys.modules["torch"] = _torch_mock

# ---------------------------------------------------------------------------
# Patch SQLite compiler so it can handle PostgreSQL-specific types
# ---------------------------------------------------------------------------
from sqlalchemy.dialects.sqlite.base import SQLiteTypeCompiler  # noqa: E402

_PGTYPE_MAP = {
    "JSONB": "JSON",
    "ARRAY": "JSON",
    "JSON": "JSON",
    "UUID": "VARCHAR(36)",
    "BYTEA": "BLOB",
    "INET": "VARCHAR(45)",
    "TSVECTOR": "TEXT",
}

_original_visit = getattr(SQLiteTypeCompiler, "visit_unsupported_compilation", None)


def _sqlite_visit_unsupported(self, element, err, **kw):  # type: ignore[override]
    visit_name = getattr(element, "__visit_name__", None)
    mapped = _PGTYPE_MAP.get(visit_name)
    if mapped:
        return mapped
    return "TEXT"


SQLiteTypeCompiler.visit_unsupported_compilation = _sqlite_visit_unsupported

# Patch PostgreSQL dialect types so models compile under SQLite
import sqlalchemy.dialects.postgresql as _pg  # noqa: E402
from sqlalchemy.types import JSON, String, TypeDecorator  # noqa: E402
import uuid as _uuid_mod  # noqa: E402

_OrigUUID = _pg.UUID


class _SQLiteUUID(TypeDecorator):
    impl = String
    cache_ok = True

    def __init__(self, as_uuid: bool = False, **kw):
        self.as_uuid = as_uuid
        super().__init__(**kw)

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(_OrigUUID(as_uuid=self.as_uuid))
        return dialect.type_descriptor(String(36))

    def process_bind_param(self, value, dialect):
        if value is None or dialect.name == "postgresql":
            return value
        return str(value)

    def process_result_value(self, value, dialect):
        if value is None or dialect.name == "postgresql":
            return value
        if self.as_uuid:
            try:
                return _uuid_mod.UUID(value)
            except (ValueError, TypeError):
                return value
        return value


class _SQLiteARRAY(TypeDecorator):
    """Map PostgreSQL ARRAY to JSON text for SQLite tests."""
    impl = String
    cache_ok = True

    def __init__(self, item_type=None, *args, **kw):
        super().__init__(*args, **kw)

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(_pg.ARRAY(String))
        return dialect.type_descriptor(String(2000))

    def process_bind_param(self, value, dialect):
        if value is None or dialect.name == "postgresql":
            return value
        import json
        return json.dumps(value)

    def process_result_value(self, value, dialect):
        if value is None or dialect.name == "postgresql":
            return value
        import json
        try:
            return json.loads(value)
        except (ValueError, TypeError):
            return value

_pg.JSONB = JSON  # type: ignore[attr-defined]
_pg.UUID = _SQLiteUUID  # type: ignore[attr-defined]
_pg.ARRAY = _SQLiteARRAY  # type: ignore[attr-defined]

# ---------------------------------------------------------------------------
# Now import app code (after patches)
# ---------------------------------------------------------------------------
from app.core.dependencies import get_db, get_redis  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402
import app.models as _registered_models  # noqa: F401,E402 — all ORM tables on Base.metadata
from app.models.tenant import Company  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@event.listens_for(engine.sync_engine, "connect")
def _sqlite_register_pg_compat(dbapi_conn, _connection_record):
    """SQLite tests: emulate PostgreSQL ``uuid_generate_v4()`` used in server_default."""
    import uuid as _uuid_mod

    dbapi_conn.create_function("uuid_generate_v4", 0, lambda: str(_uuid_mod.uuid4()))


# Redis mock for tests (in-memory dict pretending to be redis)
class _FakeRedis:
    def __init__(self):
        self._data: dict = {}

    async def ping(self):
        return True

    async def get(self, key):
        return self._data.get(key)

    async def set(self, key, value, nx=False, ex=None, px=None, **kw):
        # Mirror real redis: SET ... NX returns None if the key already exists,
        # True otherwise. Needed by idempotency/leader-lock style callers.
        if nx and key in self._data:
            return None
        self._data[key] = value
        return True

    async def delete(self, *keys):
        for k in keys:
            self._data.pop(k, None)

    async def incr(self, key):
        try:
            current = int(self._data.get(key, 0))
        except (TypeError, ValueError):
            current = 0
        self._data[key] = str(current + 1)
        return current + 1

    async def expire(self, key, seconds):
        return True

    async def publish(self, channel, message):
        ch = channel.decode("utf-8") if isinstance(channel, bytes) else str(channel)
        self._data.setdefault(f"_pub:{ch}", []).append(message)
        return 1

    async def lpush(self, key, *values):
        lst = self._data.setdefault(key, [])
        if not isinstance(lst, list):
            lst = []
            self._data[key] = lst
        for v in values:
            lst.insert(0, v)

    async def rpush(self, key, *values):
        lst = self._data.setdefault(key, [])
        if not isinstance(lst, list):
            lst = []
            self._data[key] = lst
        for v in values:
            lst.append(v.encode() if isinstance(v, str) else v)

    async def llen(self, key):
        lst = self._data.get(key, [])
        return len(lst) if isinstance(lst, list) else 0

    async def lrange(self, key, start: int, end: int):
        lst = self._data.get(key, [])
        if not isinstance(lst, list):
            return []
        return lst[start : end + 1 if end >= 0 else None]

    async def ltrim(self, key, start: int, end: int):
        lst = self._data.get(key, [])
        if not isinstance(lst, list):
            return True
        self._data[key] = lst[start : end + 1]
        return True

    async def brpop(self, *keys: str, timeout: int = 0):
        """จำลอง BRPOP — pop จากหางของ list (ฝั่งขวา) ตรงกับ LPUSH ที่หัว."""
        import asyncio

        if not keys:
            return None
        key = keys[0]
        await asyncio.sleep(0.001 if not timeout else min(float(timeout), 0.05))
        lst = self._data.get(key)
        if not isinstance(lst, list) or not lst:
            return None
        val = lst.pop()
        return (key, val)

    async def scan_iter(self, match: str, count: int | None = None, **_kwargs):
        import fnmatch

        _ = count  # real Redis uses count as a hint; FakeRedis yields all matches
        pat = match.replace("*", "*")  # glob style
        for k in list(self._data.keys()):
            if fnmatch.fnmatch(k, pat):
                yield k

    # --- Redis Streams (event consumer XREADGROUP path) ---
    async def xgroup_create(self, name, groupname, id="$", mkstream=False):
        streams = self._data.setdefault("_streams", {})
        if name not in streams:
            if not mkstream:
                raise Exception("ERR no such key")
            streams[name] = {"entries": [], "groups": {}}
        groups = streams[name]["groups"]
        if groupname in groups:
            raise Exception("BUSYGROUP Consumer Group name already exists")
        groups[groupname] = {"last_id": id, "pending": {}}
        return True

    async def xadd(self, name, fields, id="*", maxlen=None, approximate=True):
        streams = self._data.setdefault("_streams", {})
        stream = streams.setdefault(name, {"entries": [], "groups": {}})
        entries = stream["entries"]
        seq = len(entries) + 1
        msg_id = f"0-{seq}".encode()
        encoded = {
            (k.encode() if isinstance(k, str) else k): (
                v.encode() if isinstance(v, str) else v
            )
            for k, v in fields.items()
        }
        entries.append((msg_id, encoded))
        if maxlen is not None and len(entries) > maxlen:
            stream["entries"] = entries[-maxlen:]
        return msg_id

    async def xreadgroup(
        self, groupname, consumername, streams, count=None, block=None, noack=False
    ):
        import asyncio

        if block:
            await asyncio.sleep(min(float(block) / 1000.0, 0.05))
        out = []
        all_streams = self._data.setdefault("_streams", {})
        for stream_key, _id in streams.items():
            stream = all_streams.get(stream_key)
            if not stream:
                continue
            group = stream["groups"].get(groupname)
            if not group:
                continue
            delivered = []
            for msg_id, fields in stream["entries"]:
                sid = msg_id.decode() if isinstance(msg_id, bytes) else str(msg_id)
                if sid in group["pending"]:
                    continue
                # Only deliver never-acked messages once for ">" reads.
                if _id == ">" and sid in group.get("acked", set()):
                    continue
                if sid not in group.setdefault("acked", set()):
                    group["pending"][sid] = consumername
                    delivered.append((msg_id, fields))
                    if count and len(delivered) >= count:
                        break
            if delivered:
                out.append((stream_key.encode() if isinstance(stream_key, str) else stream_key, delivered))
        return out

    async def xack(self, name, groupname, *ids):
        stream = self._data.get("_streams", {}).get(name)
        if not stream:
            return 0
        group = stream["groups"].get(groupname)
        if not group:
            return 0
        n = 0
        for mid in ids:
            sid = mid.decode() if isinstance(mid, bytes) else str(mid)
            if group["pending"].pop(sid, None) is not None:
                group.setdefault("acked", set()).add(sid)
                n += 1
        return n

    async def xlen(self, name):
        stream = self._data.get("_streams", {}).get(name)
        if not stream:
            return 0
        return len(stream["entries"])

    async def xpending(self, name, groupname, *args, **kwargs):
        stream = self._data.get("_streams", {}).get(name)
        if not stream:
            return [0, None, None, []]
        group = stream["groups"].get(groupname)
        if not group:
            return [0, None, None, []]
        pending = group.get("pending", {})
        ids = sorted(pending.keys())
        return [len(pending), ids[0] if ids else None, ids[-1] if ids else None, []]

    async def xautoclaim(
        self,
        name=None,
        groupname=None,
        consumername=None,
        min_idle_time=0,
        start_id="0-0",
        count=100,
        *args,
        **kwargs,
    ):
        # Support both keyword and positional redis-py call styles.
        if name is None and args:
            name = args[0] if len(args) > 0 else kwargs.get("name")
        if groupname is None and len(args) > 1:
            groupname = args[1]
        if consumername is None and len(args) > 2:
            consumername = args[2]
        if min_idle_time == 0 and len(args) > 3:
            min_idle_time = args[3]
        if start_id == "0-0" and len(args) > 4:
            start_id = args[4]
        stream = self._data.get("_streams", {}).get(name)
        if not stream:
            return [start_id.encode() if isinstance(start_id, str) else start_id, []]
        group = stream["groups"].get(groupname)
        if not group:
            return [start_id.encode() if isinstance(start_id, str) else start_id, []]
        claimed = []
        next_id = start_id
        for msg_id, fields in stream["entries"]:
            sid = msg_id.decode() if isinstance(msg_id, bytes) else str(msg_id)
            if sid not in group.get("pending", {}):
                continue
            # Reclaim regardless of previous consumer (idle time ignored in fake).
            group["pending"][sid] = consumername
            claimed.append((msg_id, fields))
            next_id = sid
            if count and len(claimed) >= count:
                break
        return [
            next_id.encode() if isinstance(next_id, str) else next_id,
            claimed,
        ]

    async def aclose(self):
        pass

_fake_redis = _FakeRedis()


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(autouse=True)
async def setup_database():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(autouse=True)
async def _clear_auth_redis_state():
    """The FakeRedis lives for the whole session — purge auth keys (revocation,
    lockout counters) between tests so one test's revocations/lockouts can't
    leak into the next."""
    yield
    for k in list(_fake_redis._data.keys()):
        if isinstance(k, str) and k.startswith("ivap:auth:"):
            _fake_redis._data.pop(k, None)


async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
    async with TestSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


fastapi_app.dependency_overrides[get_db] = override_get_db


async def override_get_redis():
    yield _fake_redis

fastapi_app.dependency_overrides[get_redis] = override_get_redis

# Also set app.state.redis for code that accesses it directly (e.g. WebSocket handlers)
fastapi_app.state.redis = _fake_redis

# Initialize FastAPICache with in-memory backend for tests
from fastapi_cache import FastAPICache  # noqa: E402
from fastapi_cache.backends.inmemory import InMemoryBackend  # noqa: E402
FastAPICache.init(InMemoryBackend(), prefix="test-cache")

# Rate limits (e.g. login 5/min) share 127.0.0.1 across the suite — disable in tests.
from app.core.limiter import limiter  # noqa: E402

limiter.enabled = False


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    async with TestSessionLocal() as session:
        yield session


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=fastapi_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest_asyncio.fixture
async def test_company(db_session: AsyncSession) -> Company:
    company = Company(
        id=uuid4(),
        name="Test Corp",
        slug="test-corp",
        description="A test company",
    )
    db_session.add(company)
    await db_session.commit()
    await db_session.refresh(company)
    return company


@pytest_asyncio.fixture
async def superadmin_user(db_session: AsyncSession) -> User:
    user = User(
        id=uuid4(),
        email="superadmin@test.com",
        hashed_password=hash_password("password123"),
        full_name="Super Admin",
        role=UserRole.SUPERADMIN.value,
        company_id=None,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def company_admin_user(db_session: AsyncSession, test_company: Company) -> User:
    user = User(
        id=uuid4(),
        email="admin@test-corp.com",
        hashed_password=hash_password("password123"),
        full_name="Company Admin",
        role=UserRole.COMPANY_ADMIN.value,
        company_id=test_company.id,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def normal_user(db_session: AsyncSession, test_company: Company) -> User:
    user = User(
        id=uuid4(),
        email="user@test-corp.com",
        hashed_password=hash_password("password123"),
        full_name="Normal User",
        role=UserRole.USER.value,
        company_id=test_company.id,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


def get_auth_headers(user: User) -> dict[str, str]:
    from app.core.security import create_access_token

    token = create_access_token(
        user_id=user.id,
        company_id=user.company_id,
        role=user.role,
    )
    return {"Authorization": f"Bearer {token}"}
