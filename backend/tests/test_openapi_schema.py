"""OpenAPI schema completeness gate (Phase G4).

Guards that the generated schema builds and that every documented operation is
tagged (so the docs / generated clients stay organised). response_model is a
convention (see docs/api-versioning.md), not enforced here — many endpoints
intentionally return files / streaming / 204 / free-form aggregates.
"""

from app.main import app

_HTTP_METHODS = {"get", "post", "put", "patch", "delete"}


def test_openapi_schema_builds():
    schema = app.openapi()
    assert schema["openapi"].startswith("3.")
    assert schema["info"]["title"]
    assert len(schema["paths"]) > 50  # full surface present


def test_every_operation_is_tagged():
    schema = app.openapi()
    untagged: list[str] = []
    for path, ops in schema["paths"].items():
        for method, op in ops.items():
            if method.lower() not in _HTTP_METHODS:
                continue
            if not op.get("tags"):
                untagged.append(f"{method.upper()} {path}")
    assert untagged == [], f"operations missing OpenAPI tags: {untagged}"
