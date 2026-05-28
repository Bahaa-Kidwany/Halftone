from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import Image
from PySide6 import QtWidgets

from ui import HalftoneApp, apply_industrial_theme


def _ensure_image(path: Path) -> None:
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (640, 420), (180, 185, 190)).save(path)


def _set_combo_text(combo, text: str) -> None:
    idx = combo.findText(text)
    if idx >= 0:
        combo.setCurrentIndex(idx)
        return
    for i in range(combo.count()):
        item = combo.itemText(i)
        if text in item:
            combo.setCurrentIndex(i)
            return
    raise ValueError(f"Missing combo option: {text}")


def _apply_mount_settings(win: HalftoneApp, mount_cfg: dict[str, Any]) -> None:
    enabled = bool(mount_cfg.get("enabled", False))
    win.mount_enable_checkbox.setChecked(enabled)
    if not enabled:
        return

    feature = str(mount_cfg.get("feature", "Hole"))
    _set_combo_text(win.mount_feature_type_combo, feature)
    page_key = win._current_mount_feature_key()
    page = win.mount_feature_pages[page_key]

    _set_combo_text(page["reference_combo"], str(mount_cfg.get("reference", "FLANGE")))
    _set_combo_text(page["mode_combo"], str(mount_cfg.get("mode", "Pitch")))
    page["side_left"].setChecked(bool(mount_cfg.get("left", True)))
    page["side_right"].setChecked(bool(mount_cfg.get("right", True)))
    page["side_top"].setChecked(bool(mount_cfg.get("top", True)))
    page["side_bottom"].setChecked(bool(mount_cfg.get("bottom", True)))

    page["pitch_edit"].setText(str(mount_cfg.get("pitch_mm", 300)))
    page["count_edit"].setText(str(mount_cfg.get("count", 4)))
    page["corner_keepout_edit"].setText(str(mount_cfg.get("keepout_mm", 30)))
    page["edge_offset_auto_checkbox"].setChecked(bool(mount_cfg.get("auto_offset", True)))
    page["edge_offset_edit"].setText(str(mount_cfg.get("edge_offset_mm", 0)))
    page["export_mount_checkbox"].setChecked(bool(mount_cfg.get("export_mount", True)))
    page["export_mark_checkbox"].setChecked(bool(mount_cfg.get("export_mark", False)))
    page["numbering_checkbox"].setChecked(bool(mount_cfg.get("numbering", False)))
    if page["numbering_checkbox"].isChecked():
        _set_combo_text(
            page["numbering_corner_combo"],
            str(mount_cfg.get("numbering_position", "Top Center (Safe)")),
        )
        page["numbering_text_size_edit"].setText(str(mount_cfg.get("numbering_size_mm", 6)))

    if page_key == "hole":
        page["hole_diameter_edit"].setText(str(mount_cfg.get("hole_diameter_mm", 8)))
    elif page_key == "slot":
        page["slot_width_edit"].setText(str(mount_cfg.get("slot_width_mm", 6)))
        page["slot_length_edit"].setText(str(mount_cfg.get("slot_length_mm", 16)))
    else:
        page["tab_width_edit"].setText(str(mount_cfg.get("tab_width_mm", 12)))
        page["tab_height_edit"].setText(str(mount_cfg.get("tab_height_mm", 6)))
        page["tab_inset_edit"].setText(str(mount_cfg.get("tab_inset_mm", 0)))


def _apply_scenario(win: HalftoneApp, img_path: Path, scenario: dict[str, Any]) -> None:
    win.img_path_edit.setText(str(img_path))
    _set_combo_text(win.panel_mode_combo, "Symmetry")
    _set_combo_text(win.std_panel_combo, "1 x 2")
    win.facade_w_edit.setText(str(scenario.get("facade_w_m", 2.0)))
    win.facade_h_edit.setText(str(scenario.get("facade_h_m", 2.0)))
    win.dpi_edit.setText(str(scenario.get("dpi", 30)))
    win.spacing_edit.setText(str(scenario.get("spacing_mm", 100)))
    win.cell_size_edit.setText(str(scenario.get("cell_size_mm", 25)))
    win.min_size_edit.setText(str(scenario.get("min_size_mm", 3)))
    win.max_size_edit.setText(str(scenario.get("max_size_mm", 20)))
    win.gamma_edit.setText(str(scenario.get("gamma", 1.5)))
    win.dark_big_checkbox.setChecked(bool(scenario.get("dark_big", True)))
    _set_combo_text(win.size_step_combo, str(scenario.get("size_step", "Free")))
    if "size_step_custom_mm" in scenario:
        win.size_step_custom_edit.setText(str(scenario["size_step_custom_mm"]))
    _apply_mount_settings(win, scenario.get("mount", {"enabled": False}))


def _collect_metrics(panels) -> dict[str, int]:
    return {
        "panels": len(panels),
        "holes": sum(len(panel.shapes) for panel in panels),
        "mount_features": sum(len(panel.mount_features) for panel in panels),
        "mount_marks": sum(1 for panel in panels if panel.mount_mark is not None),
    }


def _scenario_definitions() -> list[dict[str, Any]]:
    return [
        {
            "name": "default_2x2_no_mount",
            "facade_w_m": 2.0,
            "facade_h_m": 2.0,
            "dpi": 30,
            "size_step": "Free",
            "mount": {"enabled": False},
        },
        {
            "name": "mount_hole_pitch",
            "facade_w_m": 2.0,
            "facade_h_m": 2.0,
            "dpi": 30,
            "size_step": "1.0 mm",
            "mount": {
                "enabled": True,
                "feature": "Hole",
                "mode": "Pitch",
                "pitch_mm": 250,
                "keepout_mm": 20,
                "hole_diameter_mm": 8,
                "numbering": True,
                "numbering_position": "Near Features (Safe)",
                "numbering_size_mm": 5,
                "export_mount": True,
                "export_mark": True,
            },
        },
        {
            "name": "step2_quantized",
            "facade_w_m": 2.0,
            "facade_h_m": 2.0,
            "dpi": 30,
            "size_step": "2.0 mm",
            "mount": {"enabled": False},
        },
    ]


def main() -> int:
    baseline_path = ROOT / "output_halftone" / "golden_baseline" / "baseline_metrics.json"
    if not baseline_path.exists():
        print("baseline_metrics.json not found. Run scripts/golden_baseline.py first.")
        return 2
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    baseline_scenarios = {
        str(item["name"]): item for item in baseline.get("scenarios", [])
    }

    img_path = ROOT / "output_halftone" / "golden_baseline" / "golden_input.png"
    _ensure_image(img_path)

    app = QtWidgets.QApplication([])
    apply_industrial_theme(app)
    win = HalftoneApp()

    ok = True
    for scenario in _scenario_definitions():
        name = str(scenario["name"])
        if name not in baseline_scenarios:
            ok = False
            print(f"Missing baseline scenario: {name}")
            continue

        _apply_scenario(win, img_path, scenario)
        cfg = win._collect_pipeline_config()
        panels, grid, _logs = win._build_panels_with_halftone_from_config(cfg, preview_mode=False)
        current = {
            "grid": {"rows": int(grid.rows), "cols": int(grid.cols)},
            "metrics": _collect_metrics(panels),
        }
        expected = baseline_scenarios[name]

        if current["grid"] != expected.get("grid"):
            ok = False
            print(
                f"[{name}] grid mismatch: current={current['grid']} "
                f"baseline={expected.get('grid')}"
            )
        if current["metrics"] != expected.get("metrics"):
            ok = False
            print(
                f"[{name}] metrics mismatch: current={current['metrics']} "
                f"baseline={expected.get('metrics')}"
            )

    win.close()
    app.quit()
    if ok:
        print("Golden compare passed.")
        return 0
    print("Golden compare failed.")
    return 1


if __name__ == "__main__":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    raise SystemExit(main())
