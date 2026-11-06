"""Contract tests — schemathesis fuzzes the OpenAPI schema and asserts the API
never 5xx's on a well-typed-but-adversarial GET request.

Scope (deliberately conservative for an in-process, property-based run):
- **GET collection endpoints only.** Fuzzing POST/PUT/DELETE would create/delete
  real rows; path-param endpoints just 404 on random UUIDs. Collection GETs
  exercise real query-param handling (pagination, filters), which is where a
  crash-on-bad-input actually hides.
- Primary check is ``not_a_server_error``: no generated input may produce a 5xx.
  (Full ``response_schema_conformance`` is intentionally not asserted here — the
  3.0.3 schema downgrade below loses fidelity on error bodies and would flag
  noise rather than real contract breaks.)

A superadmin token is seeded per case so endpoints run their real handler.
"""

from uuid import uuid4

import pytest

from tests.conftest import TestSessionLocal, _fake_redis, fastapi_app

# Slow (in-process property-based) + optional dep — its own CI step runs it.
pytestmark = pytest.mark.contract

schemathesis = pytest.importorskip("schemathesis")
from hypothesis import HealthCheck, settings

from app.core.security import create_access_token, hash_password
from app.models.user import User, UserRole

# FastAPI + Pydantic v2 emit OpenAPI 3.1. Schemathesis 4 parses 3.1 natively,
# but we still advertise 3.0.3 for the contract run to keep error-body fidelity
# noise down (same rationale as before).
fastapi_app.openapi_version = "3.0.3"
fastapi_app.openapi_schema = None

# A representative slice of collection endpoints (no path params), one per major
# concern: auth, tenant resources, settings, platform. Kept small on purpose —
# schemathesis runs the app in-process per case, so the set is a sample, not a
# sweep.
_INCLUDE = (
    r"/api/v1/("
    r"cameras|pipelines|events|"
    r"system/features|"
    r"auth/feature-flags"
    r")$"
)

# schemathesis 4 `from_asgi` boots the FastAPI lifespan to fetch /openapi.json,
# which replaces app.state.redis with a real client. Restore the suite FakeRedis
# (and in-memory FastAPICache) so other tests keep working when this module is
# collected alongside them.
schema = schemathesis.openapi.from_asgi("/openapi.json", fastapi_app).include(
    method="GET", path_regex=_INCLUDE
)
fastapi_app.state.redis = _fake_redis
from fastapi_cache import FastAPICache
from fastapi_cache.backends.inmemory import InMemoryBackend

FastAPICache.init(InMemoryBackend(), prefix="test-cache")

_AUTH: dict[str, str] = {}


@pytest.fixture(autouse=True)
async def _seed_superadmin():
    async with TestSessionLocal() as session:
        user = User(
            id=uuid4(),
            email=f"contract-{uuid4().hex[:8]}@test.io",
            hashed_password=hash_password("password123"),
            full_name="Contract Bot",
            role=UserRole.SUPERADMIN.value,
            company_id=None,
        )
        session.add(user)
        await session.commit()
        token = create_access_token(user_id=user.id, company_id=None, role=user.role)
    _AUTH["Authorization"] = f"Bearer {token}"
    yield
    _AUTH.clear()


@schema.parametrize()
@settings(
    max_examples=4,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture, HealthCheck.too_slow],
)
def test_get_endpoints_never_5xx(case):
    # schemathesis 4: Case.call_asgi → Case.call (ASGI app is bound on the schema).
    response = case.call(headers=_AUTH)
    case.validate_response(response, checks=(schemathesis.checks.not_a_server_error,))
