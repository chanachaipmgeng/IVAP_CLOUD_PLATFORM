import os
from typing import Any, TypedDict


class PlatformModelDef(TypedDict):
    key: str
    name: str
    file_path: str
    model_type: str
    algorithm_code: str | None
    version: str | None
    config: dict[str, Any] | None


YOLOV8N_PATH = os.environ.get("YOLOV8N_PATH", "/app/models_store/yolov8n.pt")
IVAP_TH_PPE_CORE_PATH = os.environ.get(
    "IVAP_TH_PPE_CORE_PATH", "/app/models_store/ivap_th_ppe_core_v1.pt"
)

PLATFORM_MODEL_CATALOG: list[PlatformModelDef] = [
    {
        "key": "yolov8n",
        "name": "YOLOv8 Person",
        "file_path": YOLOV8N_PATH,
        "model_type": "yolov8",
        "algorithm_code": None,
        "version": "8n",
        "config": {"cascade_role": "person_detection"},
    },
    {
        "key": "th_ppe_core",
        "name": "IVAP TH PPE Core v1",
        "file_path": IVAP_TH_PPE_CORE_PATH,
        "model_type": "yolov8",
        "algorithm_code": "safety_helmet",
        "version": "v1",
        "config": {"cascade_role": "attribute_detection"},
    },
]
