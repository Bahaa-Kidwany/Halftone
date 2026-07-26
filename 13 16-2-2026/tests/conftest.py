"""
Shared fixtures and helpers for the Halftone test suite.

Provides lightweight mock objects that simulate the Qt UI without requiring
a live QApplication, enabling pure-logic tests to run in CI.
"""
from __future__ import annotations

import sys
import os
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

# ---------------------------------------------------------------------------
# Make the project root importable so `import panels`, `import app_ui.…` etc.
# work from within the tests/ directory.
# ---------------------------------------------------------------------------
_PROJECT_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)


# ---------------------------------------------------------------------------
# Lightweight QLineEdit / QComboBox / QCheckBox stubs
# ---------------------------------------------------------------------------

class FakeLineEdit:
    """Mimics QLineEdit for pure-logic tests."""
    def __init__(self, text: str = ""):
        self._text = text

    def text(self) -> str:
        return self._text

    def setText(self, v: str):
        self._text = v

    def setEnabled(self, _: bool):
        pass

    def setValidator(self, _):
        pass

    def setToolTip(self, _: str):
        pass

    def setPlaceholderText(self, _: str):
        pass


class FakeComboBox:
    """Mimics QComboBox for pure-logic tests."""
    def __init__(self, items: list[str] | None = None, current_index: int = 0):
        self._items = list(items or [])
        self._current_index = min(current_index, max(0, len(self._items) - 1))

    def addItems(self, items: list[str]):
        self._items.extend(items)

    def currentText(self) -> str:
        if 0 <= self._current_index < len(self._items):
            return self._items[self._current_index]
        return ""

    def currentIndex(self) -> int:
        return self._current_index

    def setCurrentIndex(self, idx: int):
        self._current_index = idx

    def setCurrentText(self, text: str):
        try:
            self._current_index = self._items.index(text)
        except ValueError:
            pass

    def findText(self, text: str) -> int:
        try:
            return self._items.index(text)
        except ValueError:
            return -1

    def count(self) -> int:
        return len(self._items)

    def setEnabled(self, _: bool):
        pass


class FakeCheckBox:
    """Mimics QCheckBox / QAbstractButton for pure-logic tests."""
    def __init__(self, checked: bool = False):
        self._checked = checked

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, v: bool):
        self._checked = v

    def setEnabled(self, _: bool):
        pass


class FakeSlider:
    """Mimics QSlider for pure-logic tests."""
    def __init__(self, value: int = 0):
        self._value = value

    def value(self) -> int:
        return self._value

    def setValue(self, v: int):
        self._value = v

    def setEnabled(self, _: bool):
        pass


class FakeDoubleSpinBox:
    """Mimics QDoubleSpinBox for pure-logic tests."""
    def __init__(self, value: float = 0.0):
        self._value = float(value)

    def value(self) -> float:
        return self._value

    def setValue(self, v: float):
        self._value = float(v)

    def setRange(self, *_):
        pass

    def setSingleStep(self, *_):
        pass

    def setDecimals(self, *_):
        pass

    def setEnabled(self, _: bool):
        pass


class FakeStackedWidget:
    """Mimics QStackedWidget."""
    def __init__(self):
        self._index = 0
        self._widgets: list = []

    def setCurrentIndex(self, idx: int):
        self._index = idx

    def currentIndex(self) -> int:
        return self._index

    def addWidget(self, w):
        self._widgets.append(w)

    def setEnabled(self, _: bool):
        pass


# ---------------------------------------------------------------------------
# Fixture: minimal "app" mock that satisfies mounting_service / pipeline_service
# ---------------------------------------------------------------------------

def _make_float_parser():
    """Return a function that mimics ShellMixin._f(edit, name)."""
    def _f(edit, name: str) -> float:
        try:
            return float(edit.text().strip())
        except Exception:
            raise ValueError(f"Invalid numeric value for: {name}")
    return _f


@pytest.fixture
def mock_app():
    """
    Build a minimal mock app namespace that satisfies the widget attribute
    lookups in mounting_service.build_mounting_spec_from_ui() and
    pipeline_service.collect_pipeline_config().
    """
    app = SimpleNamespace()
    app._f = _make_float_parser()

    # ── Mounting: global ───────────────────────────────────────────────────
    app.mount_enable_checkbox = FakeCheckBox(True)
    app.mount_reference_combo = FakeComboBox(["FLANGE", "GROSS", "NET"], 0)
    app.mount_side_left = FakeCheckBox(True)
    app.mount_side_right = FakeCheckBox(True)
    app.mount_side_top = FakeCheckBox(True)
    app.mount_side_bottom = FakeCheckBox(True)
    app.mount_corner_keepout_edit = FakeLineEdit("30")
    app.mount_edge_offset_auto_checkbox = FakeCheckBox(True)
    app.mount_edge_offset_edit = FakeLineEdit("0")
    app.mount_export_mount_checkbox = FakeCheckBox(True)
    app.mount_export_mark_checkbox = FakeCheckBox(False)
    app.mount_numbering_checkbox = FakeCheckBox(False)
    app.mount_numbering_corner_combo = FakeComboBox(
        ["Top Center (Safe)", "Bottom Center (Safe)"], 0
    )
    app.mount_numbering_text_size_edit = FakeLineEdit("6")

    # ── Edge clearances ────────────────────────────────────────────────────
    app.ec_top_edit = FakeLineEdit("0")
    app.ec_bottom_edit = FakeLineEdit("0")
    app.ec_left_edit = FakeLineEdit("0")
    app.ec_right_edit = FakeLineEdit("0")

    # ── Vertical axis (left/right) ─────────────────────────────────────────
    app.mount_v_feature_combo = FakeComboBox(
        ["None", "Hole", "Slot", "Tab", "L-Shape Slot"], 0
    )
    app.mount_v_mode_combo = FakeComboBox(["Pitch (mm)", "Count (N)"], 0)
    app.mount_v_pitch_edit = FakeLineEdit("300")
    app.mount_v_count_edit = FakeLineEdit("4")
    app.mount_v_feature_pages: dict[str, dict] = {
        "none": {},
        "hole": {"hole_diameter_edit": FakeLineEdit("8")},
        "slot": {
            "slot_width_edit": FakeLineEdit("6"),
            "slot_length_edit": FakeLineEdit("16"),
        },
        "tab": {
            "tab_width_edit": FakeLineEdit("12"),
            "tab_height_edit": FakeLineEdit("6"),
            "tab_inset_edit": FakeLineEdit("0"),
        },
        "l_slot": {
            "l_slot_length_edit": FakeLineEdit("20"),
            "l_slot_width_edit": FakeLineEdit("12"),
            "l_slot_track_edit": FakeLineEdit("6"),
        },
    }
    app.mount_v_feature_stack = FakeStackedWidget()

    # ── Horizontal axis (top/bottom) ───────────────────────────────────────
    app.mount_h_feature_combo = FakeComboBox(
        ["None", "Hole", "Slot", "Tab", "L-Shape Slot"], 0
    )
    app.mount_h_mode_combo = FakeComboBox(["Pitch (mm)", "Count (N)"], 0)
    app.mount_h_pitch_edit = FakeLineEdit("300")
    app.mount_h_count_edit = FakeLineEdit("4")
    app.mount_h_feature_pages: dict[str, dict] = {
        "none": {},
        "hole": {"hole_diameter_edit": FakeLineEdit("8")},
        "slot": {
            "slot_width_edit": FakeLineEdit("6"),
            "slot_length_edit": FakeLineEdit("16"),
        },
        "tab": {
            "tab_width_edit": FakeLineEdit("12"),
            "tab_height_edit": FakeLineEdit("6"),
            "tab_inset_edit": FakeLineEdit("0"),
        },
        "l_slot": {
            "l_slot_length_edit": FakeLineEdit("20"),
            "l_slot_width_edit": FakeLineEdit("12"),
            "l_slot_track_edit": FakeLineEdit("6"),
        },
    }
    app.mount_h_feature_stack = FakeStackedWidget()

    # ── Pipeline: facade / panel / halftone widgets ────────────────────────
    app.img_path_edit = FakeLineEdit("")
    app.facade_w_edit = FakeLineEdit("8.0")
    app.facade_h_edit = FakeLineEdit("8.0")
    app.dpi_edit = FakeLineEdit("30")
    app.offset_x_edit = FakeLineEdit("0")
    app.offset_y_edit = FakeLineEdit("0")
    app.panel_mode_combo = FakeComboBox(["Symmetry", "Symmetry (Custom)", "Material Saving"], 0)
    app.std_panel_combo = FakeComboBox(["1 x 2", "1.25 x 2.5", "1.5 x 3", "Custom"], 0)
    app.custom_panel_w_edit = FakeLineEdit("1.0")
    app.custom_panel_h_edit = FakeLineEdit("2.0")
    app.panel_thickness_edit = FakeLineEdit("2.0")
    app.flange_all_edit = FakeLineEdit("50")
    app.cell_size_edit = FakeLineEdit("25")
    app.min_size_edit = FakeLineEdit("3")
    app.max_size_edit = FakeLineEdit("20")
    app.dark_big_checkbox = FakeCheckBox(True)
    app.shape_combo = FakeComboBox(["Circle", "Square", "Diamond", "Triangle", "Hexagon", "Star"], 0)
    app.stock_combo = FakeComboBox(["Off", "Laser", "Punch"], 0)
    app.curve_type_combo = FakeComboBox(["linear", "gamma", "s_curve"], 0)
    app.gamma_edit = FakeLineEdit("1.5")
    app.grid_mode_combo = FakeComboBox(["square", "staggered"], 0)
    app.shape_strategy_combo = FakeComboBox(["single", "by_brightness", "random"], 0)
    app.edge_margin_edit = FakeLineEdit("10")
    app.size_step_combo = FakeComboBox(["Free", "1.0 mm", "2.0 mm", "Custom"], 0)
    app.size_step_custom_edit = FakeLineEdit("0.5")
    app.solid_threshold_spinbox = FakeDoubleSpinBox(1.0)
    app.solid_threshold_slider = FakeSlider(100)
    app.solid_threshold_label = SimpleNamespace(setText=lambda *_: None)
    app.fast_preview_checkbox = FakeCheckBox(False)
    app.spacing_edit = FakeLineEdit("100")
    app.view_mode = "Facade"
    app.view_mode_combo = FakeComboBox(["Facade View", "Sheet View"], 0)
    app.render_mode_combo = FakeComboBox(["Normal"], 0)
    app.move_image_checkbox = FakeCheckBox(False)

    # _build_mounting_spec helper (mirrors the real mixin delegation)
    from app_ui.app.services.mounting_service import build_mounting_spec_from_ui
    app._build_mounting_spec = lambda: build_mounting_spec_from_ui(app)

    # _parse_size_step_mm (mirrors MountingMixin._parse_size_step_mm)
    def _parse_size_step_mm() -> float:
        text = app.size_step_combo.currentText()
        if "1.0" in text:
            return 1.0
        if "2.0" in text:
            return 2.0
        if "Custom" in text:
            v = float(app.size_step_custom_edit.text().strip())
            if v <= 0:
                raise ValueError("Custom size step must be > 0")
            return v
        return 0.0
    app._parse_size_step_mm = _parse_size_step_mm

    return app
