"""
API versioning utilities – track version lifecycle, generate deprecation
headers, and schedule sunset dates.
"""

from datetime import datetime
from enum import Enum
from typing import Dict, Optional


class VersionStatus(str, Enum):
    CURRENT = "current"
    STABLE = "stable"
    DEPRECATED = "deprecated"
    SUNSET = "sunset"


API_VERSIONS: Dict[str, Dict] = {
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


def get_version_from_path(path: str) -> Optional[str]:
    parts = path.strip("/").split("/")
    if len(parts) >= 2 and parts[0] == "api":
        v = parts[1]
        if v.startswith("v") and v[1:].isdigit():
            return v
    return None


def is_deprecated(version: str) -> bool:
    info = API_VERSIONS.get(version)
    return bool(info and info["status"] == VersionStatus.DEPRECATED)


def get_deprecation_headers(version: str) -> Dict[str, str]:
    info = API_VERSIONS.get(version)
    if not info:
        return {}
    headers: Dict[str, str] = {VERSION_HEADER: version}
    if info["status"] == VersionStatus.DEPRECATED:
        headers[DEPRECATION_HEADER] = "true"
        if info.get("deprecated_at"):
            headers[DEPRECATION_HEADER] = f'true; date="{info["deprecated_at"]}"'
    if info["status"] == VersionStatus.SUNSET and info.get("sunset_date"):
        headers[SUNSET_HEADER] = info["sunset_date"]
    return headers


def deprecate_version(version: str, date: Optional[str] = None) -> None:
    if version not in API_VERSIONS:
        return
    API_VERSIONS[version]["status"] = VersionStatus.DEPRECATED
    API_VERSIONS[version]["deprecated_at"] = date or datetime.utcnow().isoformat()
