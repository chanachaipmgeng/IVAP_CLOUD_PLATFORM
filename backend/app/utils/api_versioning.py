"""
API versioning utilities – track version lifecycle, generate deprecation
headers, and schedule sunset dates.
"""

from datetime import datetime
from enum import Enum


class VersionStatus(str, Enum):
    CURRENT = "current"
    STABLE = "stable"
    DEPRECATED = "deprecated"
    SUNSET = "sunset"


API_VERSIONS: dict[str, dict] = {
    "v1": {
        "status": VersionStatus.CURRENT,
        "released_at": "2025-01-01",
        "deprecated_at": None,
        "sunset_date": None,
        "support_until": "2027-12-31",
    },
}

VERSION_HEADER = "X-API-Version"
DEPRECATION_HEADER = "X-API-Deprecation"
SUNSET_HEADER = "X-API-Sunset"


def get_version_from_path(path: str) -> str | None:
    parts = path.strip("/").split("/")
    if len(parts) >= 2 and parts[0] == "api":
        v = parts[1]
        if v.startswith("v") and v[1:].isdigit():
            return v
    return None


def is_deprecated(version: str) -> bool:
    info = API_VERSIONS.get(version)
    return bool(info and info["status"] == VersionStatus.DEPRECATED)


def get_deprecation_headers(version: str) -> dict[str, str]:
    """Return version lifecycle headers.

    When the URI version is deprecated/sunset, emit both project ``X-API-*``
    aliases and RFC 8594 ``Deprecation`` / ``Sunset`` so gateways and SDKs can
    react without parsing OpenAPI.
    """
    info = API_VERSIONS.get(version)
    if not info:
        return {}
    headers: dict[str, str] = {VERSION_HEADER: version}
    if info["status"] == VersionStatus.DEPRECATED:
        deprecation_value = "true"
        if info.get("deprecated_at"):
            deprecation_value = f'true; date="{info["deprecated_at"]}"'
        headers[DEPRECATION_HEADER] = deprecation_value
        headers["Deprecation"] = deprecation_value
        sunset = info.get("sunset_date") or info.get("support_until")
        if sunset:
            headers[SUNSET_HEADER] = str(sunset)
            headers["Sunset"] = str(sunset)
    if info["status"] == VersionStatus.SUNSET and info.get("sunset_date"):
        headers[SUNSET_HEADER] = info["sunset_date"]
        headers["Sunset"] = info["sunset_date"]
        headers[DEPRECATION_HEADER] = "true"
        headers["Deprecation"] = "true"
    return headers


def deprecate_version(version: str, date: str | None = None) -> None:
    if version not in API_VERSIONS:
        return
    API_VERSIONS[version]["status"] = VersionStatus.DEPRECATED
    API_VERSIONS[version]["deprecated_at"] = date or datetime.now().isoformat()
