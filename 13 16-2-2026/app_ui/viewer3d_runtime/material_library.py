from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from app_ui.paths import project_root

from app_ui.viewer3d_runtime.contracts import DEFAULT_MATERIALS, MaterialPreset


def _materials_path() -> Path:
    return project_root() / "assets" / "viewer3d" / "materials" / "materials.json"


def _normalize_color(value) -> tuple[int, int, int]:
    if isinstance(value, (list, tuple)) and len(value) >= 3:
        return (
            int(max(0, min(255, int(value[0])))),
            int(max(0, min(255, int(value[1])))),
            int(max(0, min(255, int(value[2])))),
        )
    return (180, 185, 190)


def get_material_presets() -> list[MaterialPreset]:
    path = _materials_path()
    if not path.exists():
        return list(DEFAULT_MATERIALS)

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return list(DEFAULT_MATERIALS)

    rows = payload.get("materials", [])
    if not isinstance(rows, list) or not rows:
        return list(DEFAULT_MATERIALS)

    out: list[MaterialPreset] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        material_id = str(row.get("material_id", "")).strip()
        display_name = str(row.get("display_name", material_id)).strip()
        if not material_id:
            continue
        out.append(
            MaterialPreset(
                material_id=material_id,
                display_name=display_name or material_id,
                family=str(row.get("family", "Metal")),
                base_color=_normalize_color(row.get("base_color", [180, 185, 190])),
                metallic=float(row.get("metallic", 0.8)),
                roughness=float(row.get("roughness", 0.35)),
                specular=float(row.get("specular", 0.55)),
                clearcoat=float(row.get("clearcoat", 0.0)),
                default_thickness_offset_mm=float(row.get("default_thickness_offset_mm", 0.0)),
            )
        )
    if not out:
        return list(DEFAULT_MATERIALS)
    return out


def material_library_as_dicts() -> list[dict]:
    return [asdict(item) for item in get_material_presets()]
