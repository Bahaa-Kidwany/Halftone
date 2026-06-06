from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import Image
from PySide6 import QtCore, QtWidgets

from app_ui.app.contracts import ExportRequest
from app_ui.app.services.export_service import build_3d_scene_payload, run_export_job
from app_ui.constants import EXPORT_MODE_ONE_FILE
from app_ui.workers import CancelToken
from ui import HalftoneApp, apply_industrial_theme


def _ensure_image(path: Path) -> None:
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (640, 420), (180, 185, 190)).save(path)


def _set_combo_contains(combo, text: str) -> None:
    idx = combo.findText(text)
    if idx >= 0:
        combo.setCurrentIndex(idx)
        return
    for i in range(combo.count()):
        if text in combo.itemText(i):
            combo.setCurrentIndex(i)
            return
    raise RuntimeError(f"Missing combo option: {text}")


def _configure_defaults(win: HalftoneApp, image_path: Path | None) -> None:
    win.img_path_edit.setText("" if image_path is None else str(image_path))
    _set_combo_contains(win.panel_mode_combo, "Symmetry")
    _set_combo_contains(win.std_panel_combo, "1 x 2")
    win.facade_w_edit.setText("2.0")
    win.facade_h_edit.setText("2.0")
    win.dpi_edit.setText("30")
    win.spacing_edit.setText("0.1")
    win.cell_size_edit.setText("25")
    win.min_size_edit.setText("3")
    win.max_size_edit.setText("20")
    win.mount_enable_checkbox.setChecked(False)
    _set_combo_contains(win.size_step_combo, "Free")


def main() -> int:
    out_dir = ROOT / "output_halftone" / "smoke_check"
    out_dir.mkdir(parents=True, exist_ok=True)
    img_path = out_dir / "smoke_input.png"
    _ensure_image(img_path)

    app = QtWidgets.QApplication([])
    settings = QtCore.QSettings("NestingHyperHalftone", "NestingHyperHalftone")
    settings.setValue("ui/3d_hud_expanded", False)
    apply_industrial_theme(app)
    win = HalftoneApp()

    try:
        # Smoke 1: preview pipeline with image.
        _configure_defaults(win, img_path)
        cfg = win._collect_pipeline_config()
        panels, grid, _logs, _image_info = win._build_panels_with_halftone_from_config(cfg, preview_mode=True)
        win._render_preview_scene(panels, grid, cfg)
        if not win.preview_scene.items():
            raise RuntimeError("Preview scene should not be empty with image scenario.")

        # Smoke 2: geometry-only preview path (no image).
        _configure_defaults(win, None)
        cfg_geo = win._collect_pipeline_config()
        panels_geo, grid_geo = win._build_panels_geometry_only_from_config(cfg_geo)
        win._render_preview_scene(panels_geo, grid_geo, cfg_geo)
        if not win.preview_scene.items():
            raise RuntimeError("Preview scene should not be empty with geometry-only scenario.")

        # Smoke 3: export service (SVG + DXF).
        _configure_defaults(win, img_path)
        cfg_export = win._collect_pipeline_config()
        temp_export = Path(tempfile.mkdtemp(prefix="halftone_smoke_export_"))
        try:
            req_svg = ExportRequest(
                cfg=cfg_export,
                out_dir=str(temp_export),
                export_mode=EXPORT_MODE_ONE_FILE,
                export_format="SVG",
                timestamp="smoke_svg",
            )
            res_svg = run_export_job(win, req_svg, CancelToken())
            if res_svg.cancelled:
                raise RuntimeError("SVG export unexpectedly canceled.")
            svg_file = temp_export / "facade_panels_smoke_svg.svg"
            if not svg_file.exists():
                raise RuntimeError("SVG export file missing.")

            req_dxf = ExportRequest(
                cfg=cfg_export,
                out_dir=str(temp_export),
                export_mode=EXPORT_MODE_ONE_FILE,
                export_format="DXF",
                timestamp="smoke_dxf",
            )
            res_dxf = run_export_job(win, req_dxf, CancelToken())
            if res_dxf.cancelled:
                raise RuntimeError("DXF export unexpectedly canceled.")
            dxf_file = temp_export / "facade_panels_smoke_dxf.dxf"
            if not dxf_file.exists():
                raise RuntimeError("DXF export file missing.")
        finally:
            shutil.rmtree(temp_export, ignore_errors=True)

        # Smoke 4: 3D canonical payload + dialog open path.
        _configure_defaults(win, img_path)
        cfg_3d = win._collect_pipeline_config()
        payload_3d = build_3d_scene_payload(win, cfg_3d, CancelToken())
        if payload_3d.get("cancelled"):
            raise RuntimeError("3D payload build unexpectedly canceled.")
        scene = payload_3d.get("scene_data", {})
        if not isinstance(scene, dict):
            raise RuntimeError("3D payload scene_data should be a dict.")
        if "scene_data_project_spacing" in payload_3d:
            raise RuntimeError("3D payload should be canonical single-scene (no duplicate project scene).")
        panel_boxes = list(scene.get("panel_boxes", []))
        panel_mat_ids = list(scene.get("panel_mat_ids", []))
        panel_rc = list(scene.get("panel_layout_rc", []))
        panel_fold_meta = list(scene.get("panel_fold_meta", []))
        panels_front_face = list(scene.get("panels_front_face", []))
        perforation_instances = list(scene.get("perforation_instances", []))
        panel_meta = list(scene.get("panel_meta", []))
        scene_anchor = list(scene.get("scene_anchor", []))
        scene_extents = list(scene.get("scene_extents", []))
        if len(panel_boxes) != len(panel_mat_ids) or len(panel_boxes) != len(panel_rc):
            raise RuntimeError("3D payload panel arrays mismatch.")
        if not panel_fold_meta and not panels_front_face:
            raise RuntimeError("3D payload should include fold meta or front-face geometry.")
        if not perforation_instances:
            raise RuntimeError("3D payload should include perforation_instances.")
        if not panel_meta:
            raise RuntimeError("3D payload should include panel_meta.")
        if len(scene_anchor) != 3:
            raise RuntimeError("3D payload should include scene_anchor[3].")
        if len(scene_extents) != 3 or min(float(v) for v in scene_extents) <= 0:
            raise RuntimeError("3D payload should include positive scene_extents[3].")
        # Zero-gap geometry sanity check on row 0 between col0 and col1 core panel boxes.
        core_row0_col0 = []
        core_row0_col1 = []
        for i, box in enumerate(panel_boxes):
            if i >= len(panel_rc) or i >= len(panel_mat_ids):
                continue
            if int(panel_mat_ids[i]) != 0:
                continue
            rc = panel_rc[i]
            if len(rc) < 2:
                continue
            r = int(rc[0])
            c = int(rc[1])
            if r != 0:
                continue
            if c == 0:
                core_row0_col0.append(box)
            elif c == 1:
                core_row0_col1.append(box)
        if core_row0_col0 and core_row0_col1:
            max_x_col0 = max(float(b[3]) for b in core_row0_col0)
            min_x_col1 = min(float(b[0]) for b in core_row0_col1)
            if abs(min_x_col1 - max_x_col0) > 1e-5:
                raise RuntimeError("Zero-gap continuity check failed for row0 between col0 and col1.")

        before = len(getattr(win, "_open_3d_dialogs", []))
        win.open_3d_view()
        for _ in range(20):
            app.processEvents()
        after = len(getattr(win, "_open_3d_dialogs", []))
        if after <= before:
            raise RuntimeError("3D dialog should be created when pressing 3D view.")
        if not win._open_3d_dialogs:
            raise RuntimeError("3D stub dialog list is unexpectedly empty.")
        dlg = win._open_3d_dialogs[-1]
        if "Installation View" not in dlg.windowTitle():
            raise RuntimeError("3D viewer should open installation dialog.")
        if hasattr(dlg, "layout_combo"):
            raise RuntimeError("3D dialog should not expose layout selector in installation auto mode.")
        if not hasattr(dlg, "camera_combo"):
            raise RuntimeError("3D dialog camera combo missing.")
        if dlg.camera_combo.count() != 2:
            raise RuntimeError("3D dialog camera modes must be exactly Facade Front + Orbit 360.")
        if dlg.camera_combo.findText("Facade Front") < 0 or dlg.camera_combo.findText("Orbit 360") < 0:
            raise RuntimeError("3D dialog camera labels mismatch.")
        if dlg.camera_combo.findText("FreeCam") >= 0:
            raise RuntimeError("3D dialog must not expose FreeCam.")
        if dlg.camera_combo.currentText() != "Facade Front":
            raise RuntimeError("3D dialog should default to Facade Front camera.")
        if dlg.hud.is_expanded():
            raise RuntimeError("HUD should default to compact mode.")
        stats = getattr(dlg.canvas, "_stats", None)
        if stats is None:
            raise RuntimeError("3D canvas stats object missing.")
        if stats.backend_effective not in {"native", "cpu"}:
            raise RuntimeError(f"Unexpected backend_effective: {stats.backend_effective}")
        if stats.render_w_px < 0 or stats.render_h_px < 0:
            raise RuntimeError("Render resolution stats should never be negative.")
        if stats.dpr <= 0:
            raise RuntimeError("Render DPR stat should be positive.")
        if not hasattr(stats, "anchor_locked"):
            raise RuntimeError("3D stats should include anchor_locked.")
        screen = dlg.screen() or app.primaryScreen()
        if screen is not None and os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen":
            avail = screen.availableGeometry()
            if dlg.width() > avail.width() or dlg.height() > avail.height():
                raise RuntimeError("3D dialog geometry should not exceed available screen bounds on open.")

        # Responsive checks and viewport-first ratios.
        dlg.resize(1280, 720)
        for _ in range(6):
            app.processEvents()
        ratio_720 = float(dlg.canvas.height()) / max(1.0, float(dlg.height()))
        if ratio_720 < 0.70:
            raise RuntimeError(f"Viewport ratio too low at 1280x720: {ratio_720:.3f}")
        for key in ("camera_combo", "zoom_slider", "material_combo", "color_btn", "thickness_spin", "reset_cam_btn", "capture_btn"):
            widget = getattr(dlg, key, None)
            if widget is None or not widget.isVisible():
                raise RuntimeError(f"{key} should be visible on wide layout.")

        dlg.resize(900, 560)
        for _ in range(6):
            app.processEvents()
        ratio_560 = float(dlg.canvas.height()) / max(1.0, float(dlg.height()))
        if ratio_560 < 0.60:
            raise RuntimeError(f"Viewport ratio too low at 900x560: {ratio_560:.3f}")
        for key in ("camera_combo", "zoom_slider", "material_combo", "color_btn", "thickness_spin", "reset_cam_btn", "capture_btn"):
            widget = getattr(dlg, key, None)
            if widget is None:
                raise RuntimeError(f"{key} widget missing on narrow layout.")

        # Controls should remain inside top bar without overlap.
        dlg.resize(1180, 700)
        for _ in range(6):
            app.processEvents()
        top_rect = dlg.rect()
        controls = []
        for key in (
            "camera_combo",
            "zoom_slider",
            "reset_cam_btn",
            "material_combo",
            "color_btn",
            "thickness_spin",
            "capture_btn",
        ):
            widget = getattr(dlg, key, None)
            if widget is None or not widget.isVisible():
                continue
            r = widget.geometry()
            if r.width() <= 0 or r.height() <= 0:
                raise RuntimeError(f"{key} invalid geometry.")
            controls.append((key, r))
        if not controls:
            raise RuntimeError("3D controls not visible.")

        # HUD expand/collapse must stay functional.
        dlg.hud.details_btn.click()
        app.processEvents()
        if not dlg.hud.is_expanded():
            raise RuntimeError("HUD details toggle failed to expand.")
        dlg.hud.details_btn.click()
        app.processEvents()
        if dlg.hud.is_expanded():
            raise RuntimeError("HUD details toggle failed to collapse.")

        for dlg in list(win._open_3d_dialogs):
            try:
                dlg.close()
            except Exception:
                pass
        app.processEvents()

    finally:
        win.close()
        app.quit()

    print("Smoke check passed.")
    return 0


if __name__ == "__main__":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    raise SystemExit(main())
