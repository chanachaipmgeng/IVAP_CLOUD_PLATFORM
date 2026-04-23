"""เก็บประวัติ path น้ำหนักเมื่อเปลี่ยน `file_path` — ใช้ร่วม tenant + superadmin."""

from __future__ import annotations

from typing import Any

from app.models.vision import AIModel

_MAX_PREVIOUS = 20


def append_previous_file_path_on_change(model: AIModel, new_file_path: str | None) -> None:
    """ถ้า `new_file_path` ต่างจากค่าปัจจุบันและมี path เดิม — append เข้า `config.previous_file_paths`."""
    if new_file_path is None:
        return
    old = (model.file_path or "").strip()
    if not old or str(new_file_path).strip() == old:
        return
    cfg: dict[str, Any] = dict(model.config) if isinstance(model.config, dict) else {}
    prev_list = cfg.get("previous_file_paths")
    if not isinstance(prev_list, list):
        prev_list = []
    prev_list.append(old)
    cfg["previous_file_paths"] = prev_list[-_MAX_PREVIOUS:]
    model.config = cfg
