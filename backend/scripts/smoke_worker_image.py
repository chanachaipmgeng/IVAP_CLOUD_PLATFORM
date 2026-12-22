"""Smoke-check a built worker image (run by the `worker-image` CI job).

Run through the image's entrypoint so it executes as the runtime user:

    docker run --rm --network none -e SECRET_KEY=x -e DATABASE_URL=... -e REDIS_URL=... \
        ivap-worker-cpu python -m scripts.smoke_worker_image

Exits non-zero if a worker module cannot be imported (missing or incompatible
dependency / shared library), ONNX Runtime has no CPU provider, or a model
cache directory is not writable.
"""

import importlib
import logging
import pkgutil
import sys
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

PACKAGES = ("worker", "ivap_vision")
# Imported lazily by the worker, so walking its modules does not cover them.
LAZY_DEPENDENCIES = (
    "cv2",
    "av",
    "ultralytics",
    "insightface.app",
    "tritonclient.grpc",
    "psycopg2",
)


def _module_names() -> list[str]:
    names = list(LAZY_DEPENDENCIES)
    for package_name in PACKAGES:
        package = importlib.import_module(package_name)
        names.append(package_name)
        names.extend(
            m.name for m in pkgutil.walk_packages(package.__path__, f"{package_name}.")
        )
    return [n for n in names if not n.endswith(".__main__")]


def _import_failures() -> list[str]:
    failures: list[str] = []
    for name in _module_names():
        try:
            importlib.import_module(name)
        except Exception as exc:  # report every broken module, not just the first
            failures.append(f"import {name}: {exc!r}")
    return failures


def _cache_failures() -> list[str]:
    failures: list[str] = []
    # InsightFace caches under $HOME; both paths are volumes in docker-compose.yml.
    for directory in (Path.home() / ".insightface", Path("/app/.cache/yolo")):
        try:
            with tempfile.TemporaryFile(dir=directory):
                pass
        except OSError as exc:
            failures.append(f"cache dir {directory}: {exc!r}")
    return failures


def _onnxruntime_failures() -> list[str]:
    try:
        import onnxruntime

        providers = onnxruntime.get_available_providers()
    except Exception as exc:
        return [f"onnxruntime: {exc!r}"]
    if "CPUExecutionProvider" not in providers:
        return [f"onnxruntime: no CPUExecutionProvider in {providers}"]
    return []


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    failures = _import_failures() + _onnxruntime_failures() + _cache_failures()
    for failure in failures:
        logger.error("%s", failure)
    if not failures:
        logger.info("worker image OK")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
