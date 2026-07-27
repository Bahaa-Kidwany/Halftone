from __future__ import annotations

import dataclasses
import json
import os
from typing import Any

from exporters import export_svg_multi_file, export_svg_one_file
from exporters_dxf import export_dxf_multi_file, export_dxf_one_file

from app_ui.app.contracts import ExportRequest, ExportResult, PipelineConfig
from app_ui.constants import EXPORT_MODE_ONE_FILE
from app_ui.app.services.constraint_validator import validate_and_apply
from app_ui.app.services.sheet_nesting import pack_panels_save_material
from app_ui.viewer3d_runtime.scene_adapter import build_installation_scene_packet


def _flatten_rows(rows, row_len: int) -> list[float]:
    out: list[float] = []
    if not rows:
        return out
    out_extend = out.extend
    for row in rows:
        if len(row) != row_len:
            continue
        out_extend(float(v) for v in row)
    return out


def _flatten_int_rows(rows, row_len: int) -> list[int]:
    out: list[int] = []
    if not rows:
        return out
    out_extend = out.extend
    for row in rows:
        if len(row) != row_len:
            continue
        out_extend(int(v) for v in row)
    return out


def build_3d_scene_payload(app, cfg: PipelineConfig, token) -> dict[str, Any]:
    logs: list[str] = []
    layout_spacing_zero = 0.0
    cfg_signature = app._pipeline_config_signature(cfg)
    if cfg.img_path and os.path.isfile(cfg.img_path):
        cached_sig = getattr(app, "_last_3d_full_cfg_signature", None)
        cached_panels = getattr(app, "_last_3d_full_panels", None)
        cached_grid = getattr(app, "_last_3d_full_grid", None)
        if (
            isinstance(cached_sig, str)
            and cached_sig == cfg_signature
            and cached_panels is not None
            and cached_grid is not None
        ):
            panels = cached_panels
            grid = cached_grid
            logs.append("3D view: reused cached full-detail data.")
        else:
            panels, grid, build_logs, _image_info = app._build_panels_with_halftone_from_config(
                cfg,
                preview_mode=False,
            )
            logs.extend(build_logs)
            try:
                app._last_3d_full_cfg_signature = cfg_signature
                app._last_3d_full_panels = panels
                app._last_3d_full_grid = grid
            except Exception:
                # Keep 3D generation working even if cache bookkeeping fails.
                pass
    else:
        panels, grid = app._build_panels_geometry_only_from_config(cfg)
        logs.append("3D view: no image selected, showing folded panel geometry only.")
    if token.cancelled:
        return {"cancelled": True}

    scene_zero = build_installation_scene_packet(
        panels,
        float(cfg.panel_thickness_m),
    )

    scene_zero_dict = scene_zero.as_dict() if hasattr(scene_zero, "as_dict") else dict(scene_zero)

    scene_zero_dict["project_spacing_m"] = 0.0
    scene_zero_dict["layout_mode"] = "installation_auto"
    scene_zero_dict["spacing_m"] = layout_spacing_zero
    scene_zero_dict.pop("panels", None)
    scene_zero_dict["panel_boxes_flat"] = _flatten_rows(scene_zero_dict.get("panel_boxes", []), 6)
    scene_zero_dict["hole_instances_flat"] = _flatten_rows(scene_zero_dict.get("hole_instances", []), 8)
    scene_zero_dict["panel_layout_rc_flat"] = _flatten_int_rows(
        scene_zero_dict.get("panel_layout_rc", []),
        2,
    )
    scene_zero_dict["panels_front_face_flat"] = _flatten_rows(
        scene_zero_dict.get("panels_front_face", []),
        6,
    )
    scene_zero_dict["panels_returns_flat"] = _flatten_rows(
        scene_zero_dict.get("panels_returns", []),
        6,
    )
    scene_zero_dict["perforation_instances_flat"] = _flatten_rows(
        scene_zero_dict.get("perforation_instances", []),
        10,
    )
    panel_meta = []
    for row in scene_zero_dict.get("panel_meta", []):
        if len(row) != 4:
            continue
        panel_meta.extend(int(v) for v in row)
    scene_zero_dict["panel_meta_flat"] = panel_meta
    logs.append("3D view layout prepared: installation auto (contiguous rows/columns).")

    return {
        "cancelled": False,
        "logs": logs,
        "grid": grid,
        "scene_data": scene_zero_dict,
        "thickness_m": float(cfg.panel_thickness_m),
    }


def finalize_3d_scene_result(app, out: dict[str, Any]) -> tuple[bool, dict[str, Any] | None]:
    if out.get("cancelled"):
        app.log("3D view canceled.")
        app.status.showMessage("3D view canceled")
        return False, None
    for msg in out.get("logs", []):
        app.log(str(msg))
    return True, out


def run_export_job(app, req: ExportRequest, token) -> ExportResult:
    if token.cancelled:
        return ExportResult(cancelled=True)
    export_profile = str(getattr(req.cfg, "export_validation_profile", "Design") or "Design")
    profile_norm = export_profile.strip().lower()
    is_production = profile_norm.startswith("prod")

    cfg_for_export = dataclasses.replace(req.cfg)
    if is_production:
        # Production may block unsafe geometry, but it must not silently
        # generate a pattern different from the preview.
        cfg_for_export.safety_enabled = True
        cfg_for_export.safety_policy = "Fail"

    panels, _grid, logs, _image_info = app._build_panels_with_halftone_from_config(
        cfg_for_export,
        preview_mode=False,
        cancelled=lambda: token.cancelled,
    )
    if token.cancelled:
        return ExportResult(cancelled=True)

    os.makedirs(req.out_dir, exist_ok=True)
    include_mount = cfg_for_export.mount_spec.export_mount_layer
    include_mark = cfg_for_export.mount_spec.export_mark_layer and cfg_for_export.mount_spec.numbering_enabled
    spacing_m = float(cfg_for_export.spacing_m)
    out_logs = list(logs)
    total_holes = sum(len(panel.shapes) for panel in panels)
    if total_holes > 1_000_000:
        out_logs.append(
            f"WARNING: Export contains {total_holes:,} holes. This extreme density may cause performance issues or crashes in external CAD software (e.g. AutoCAD, Rhino) or web browsers opening SVGs."
        )
    out_logs.append(f"Export validation profile -> {cfg_for_export.export_validation_profile}")
    out_logs.append(f"Export validation policy -> {cfg_for_export.safety_policy}")


    # Export session validation artifact (always generated for traceability).
    report_cfg = dataclasses.replace(cfg_for_export)
    report_cfg.safety_policy = "Warn"
    report = validate_and_apply(
        panels,
        report_cfg,
        cancelled=lambda: token.cancelled,
    )
    report_payload = {
        "profile": cfg_for_export.export_validation_profile,
        "policy_for_export": cfg_for_export.safety_policy,
        "violations": len(report.violations),
        "removed_count": int(report.removed_count),
        "shrunk_count": int(report.shrunk_count),
        "blocked": bool(report.blocked),
        "warnings": list(report.warnings),
        "rules": [v.rule for v in report.violations],
    }
    report_path = os.path.join(req.out_dir, f"validation_report_{req.timestamp}.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report_payload, f, indent=2, ensure_ascii=True)
    out_logs.append(f"Validation report: {report_path}")

    placements_m: list[tuple[float, float]] | None = None
    if str(getattr(cfg_for_export, "sheet_layout_mode", "Facade Grid")) == "Save Material":
        pack = pack_panels_save_material(
            panels=panels,
            spacing_m=spacing_m,
            sheet_w_m=float(cfg_for_export.sheet_width_m),
            sheet_h_m=float(cfg_for_export.sheet_height_m),
            allow_rotate=bool(cfg_for_export.sheet_allow_rotate),
        )
        if not pack.failed:
            placements_m = [(p.x_m, p.y_m) for p in pack.placements]
            out_logs.append(
                "Sheet packing -> "
                f"mode=Save Material, packed={pack.packed_count}, "
                f"sheet={pack.sheet_w_m:.3f}x{pack.sheet_h_m:.3f}m, "
                f"utilization={pack.utilization_ratio:.3f}"
            )
        else:
            out_logs.append(
                "WARNING: Save Material packing failed for current sheet size; "
                "falling back to Facade Grid layout."
            )

    if req.export_format == "SVG":
        if req.export_mode == EXPORT_MODE_ONE_FILE:
            out_svg = os.path.join(req.out_dir, f"facade_panels_{req.timestamp}.svg")
            export_svg_one_file(
                panels,
                out_svg,
                spacing_m,
                include_mount=include_mount,
                include_mark=include_mark,
                placements_m=placements_m,
            )
            out_logs.append(f"Exported one-file SVG: {out_svg}")
        else:
            out_panels_dir = os.path.join(req.out_dir, f"panels_svg_{req.timestamp}")
            export_svg_multi_file(
                panels,
                out_panels_dir,
                include_mount=include_mount,
                include_mark=include_mark,
            )
            out_logs.append(f"Exported multi-file SVG panels to: {out_panels_dir}")
    else:
        if req.export_mode == EXPORT_MODE_ONE_FILE:
            out_dxf = os.path.join(req.out_dir, f"facade_panels_{req.timestamp}.dxf")
            export_dxf_one_file(
                panels,
                out_dxf,
                spacing_m,
                include_mount=include_mount,
                include_mark=include_mark,
                placements_m=placements_m,
            )
            out_logs.append(f"Exported one-file DXF: {out_dxf}")
        else:
            out_panels_dir = os.path.join(req.out_dir, f"panels_dxf_{req.timestamp}")
            export_dxf_multi_file(
                panels,
                out_panels_dir,
                include_mount=include_mount,
                include_mark=include_mark,
            )
            out_logs.append(f"Exported multi-file DXF panels to: {out_panels_dir}")

    return ExportResult(cancelled=False, logs=out_logs)
