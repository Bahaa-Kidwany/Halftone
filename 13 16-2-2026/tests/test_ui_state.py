"""
Test Suite 4 — UI State Desync
===============================
Validates that apply_ui_state() correctly synchronises instance variables
(like view_mode) from combo boxes even though QSignalBlocker suppresses
the normal currentIndexChanged signal path.

Key fix validated:
  Bug #3: UI State Desync on Startup — after restore, self.view_mode
  stayed at "Facade" even when the combo showed "Sheet View", because
  QSignalBlocker prevented on_view_mode_changed() from firing.  The fix
  adds explicit post-restore sync calls in apply_ui_state().

Strategy:
  _apply_widget_state uses QSignalBlocker and isinstance checks against
  real Qt widget types. We monkeypatch _apply_widget_state with a pure-
  Python version for testing, so that the outer apply_ui_state logic
  (widget resolution + post-restore handler calls) can be exercised
  without a live QApplication.
"""
from __future__ import annotations

import pytest
from unittest.mock import patch

import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from conftest import (
    FakeCheckBox,
    FakeComboBox,
    FakeLineEdit,
    FakeSlider,
    FakeStackedWidget,
)
from app_ui.app.services.ui_state_service import (
    apply_ui_state,
    _resolve_widget,
)


# ---------------------------------------------------------------------------
# Pure-Python replacement for _apply_widget_state (no QSignalBlocker)
# ---------------------------------------------------------------------------

def _apply_widget_state_fake(widget, payload):
    """Mirrors _apply_widget_state but without QSignalBlocker or isinstance checks."""
    if not isinstance(payload, dict):
        return
    kind = str(payload.get("kind", "")).strip().lower()

    if kind == "line" and isinstance(widget, FakeLineEdit):
        widget.setText(str(payload.get("value", "")))
    elif kind == "combo" and isinstance(widget, FakeComboBox):
        text = str(payload.get("text", ""))
        idx = int(payload.get("index", -1))
        found = widget.findText(text)
        if found >= 0:
            widget.setCurrentIndex(found)
        elif 0 <= idx < widget.count():
            widget.setCurrentIndex(idx)
    elif kind == "button" and isinstance(widget, FakeCheckBox):
        widget.setChecked(bool(payload.get("checked", False)))
    elif kind == "slider" and isinstance(widget, FakeSlider):
        widget.setValue(int(payload.get("value", widget.value())))


# ---------------------------------------------------------------------------
# Pure-Python capture for test roundtrips
# ---------------------------------------------------------------------------

def _capture_widget_fake(widget):
    """Mirrors _capture_widget but for fake widget types."""
    if isinstance(widget, FakeLineEdit):
        return {"kind": "line", "value": widget.text()}
    if isinstance(widget, FakeComboBox):
        return {
            "kind": "combo",
            "text": widget.currentText(),
            "index": int(widget.currentIndex()),
        }
    if isinstance(widget, FakeCheckBox):
        return {"kind": "button", "checked": bool(widget.isChecked())}
    if isinstance(widget, FakeSlider):
        return {"kind": "slider", "value": int(widget.value())}
    return None


# ---------------------------------------------------------------------------
# Mock app builder
# ---------------------------------------------------------------------------

def _make_ui_app():
    """Build a minimal app namespace for UI state tests."""
    from types import SimpleNamespace

    app = SimpleNamespace()

    # -- Simulate a small set of widgets --
    app.view_mode_combo = FakeComboBox(["Facade View", "Sheet View"], 0)
    app.render_mode_combo = FakeComboBox(["Normal", "Size View"], 0)
    app.view_mode = "Facade"

    # Mounting
    app.mount_enable_checkbox = FakeCheckBox(False)
    app.mount_v_feature_combo = FakeComboBox(
        ["None", "Hole", "Slot", "Tab", "L-Shape Slot"], 0
    )
    app.mount_h_feature_combo = FakeComboBox(
        ["None", "Hole", "Slot", "Tab", "L-Shape Slot"], 0
    )
    app.mount_v_feature_stack = FakeStackedWidget()
    app.mount_h_feature_stack = FakeStackedWidget()

    # Feature pages
    app.mount_v_feature_pages = {
        "none": {},
        "hole": {"hole_diameter_edit": FakeLineEdit("8")},
    }
    app.mount_h_feature_pages = {
        "none": {},
        "hole": {"hole_diameter_edit": FakeLineEdit("8")},
    }

    # Simple numeric fields
    app.flange_all_edit = FakeLineEdit("50")
    app.spacing_edit = FakeLineEdit("100")
    app.cell_size_edit = FakeLineEdit("25")
    app.min_size_edit = FakeLineEdit("3")
    app.max_size_edit = FakeLineEdit("20")

    # Size step
    app.size_step_combo = FakeComboBox(["Free", "1.0 mm", "2.0 mm", "Custom"], 0)

    # Track handler calls
    app._handlers_called = []

    def on_view_mode_changed(index: int):
        text = app.view_mode_combo.currentText()
        app.view_mode = "Sheet" if "Sheet" in text else "Facade"
        app._handlers_called.append("on_view_mode_changed")

    def on_mount_v_feature_changed(index: int):
        app._handlers_called.append("on_mount_v_feature_changed")

    def on_mount_h_feature_changed(index: int):
        app._handlers_called.append("on_mount_h_feature_changed")

    def on_mounting_enabled_changed(checked: bool):
        app._handlers_called.append("on_mounting_enabled_changed")

    def on_size_step_mode_changed(text: str):
        app._handlers_called.append("on_size_step_mode_changed")

    def _sync_halftone_size_bounds():
        from app_ui.app.services.pipeline_service import normalize_halftone_size_bounds

        cell_size, min_size, max_size = normalize_halftone_size_bounds(
            float(app.cell_size_edit.text()),
            float(app.min_size_edit.text()),
            float(app.max_size_edit.text()),
        )
        app.cell_size_edit.setText(str(cell_size))
        app.min_size_edit.setText(str(min_size))
        app.max_size_edit.setText(str(max_size))
        app._handlers_called.append("_sync_halftone_size_bounds")

    app.on_view_mode_changed = on_view_mode_changed
    app.on_mount_v_feature_changed = on_mount_v_feature_changed
    app.on_mount_h_feature_changed = on_mount_h_feature_changed
    app.on_mounting_enabled_changed = on_mounting_enabled_changed
    app.on_size_step_mode_changed = on_size_step_mode_changed
    app._sync_halftone_size_bounds = _sync_halftone_size_bounds

    return app


# ---------------------------------------------------------------------------
# Tests: Post-restore sync calls
# ---------------------------------------------------------------------------

class TestPostRestoreSyncCalls:
    """Verify that apply_ui_state() calls the explicit sync handlers
    after restoring widget values."""

    def _apply(self, app, state):
        """apply_ui_state with _apply_widget_state monkeypatched."""
        with patch(
            "app_ui.app.services.ui_state_service._apply_widget_state",
            _apply_widget_state_fake,
        ):
            apply_ui_state(app, state)

    def test_view_mode_handler_called(self):
        app = _make_ui_app()
        state = {
            "schema_version": 1,
            "values": {
                "view_mode_combo": {
                    "kind": "combo",
                    "text": "Sheet View",
                    "index": 1,
                },
            },
        }
        self._apply(app, state)
        assert "on_view_mode_changed" in app._handlers_called

    def test_mount_v_feature_handler_called(self):
        app = _make_ui_app()
        state = {
            "schema_version": 1,
            "values": {
                "mount_v_feature_combo": {
                    "kind": "combo",
                    "text": "Hole",
                    "index": 1,
                },
            },
        }
        self._apply(app, state)
        assert "on_mount_v_feature_changed" in app._handlers_called

    def test_mount_h_feature_handler_called(self):
        app = _make_ui_app()
        state = {"schema_version": 1, "values": {}}
        self._apply(app, state)
        assert "on_mount_h_feature_changed" in app._handlers_called

    def test_mounting_enabled_handler_called(self):
        app = _make_ui_app()
        state = {
            "schema_version": 1,
            "values": {
                "mount_enable_checkbox": {
                    "kind": "button",
                    "checked": True,
                },
            },
        }
        self._apply(app, state)
        assert "on_mounting_enabled_changed" in app._handlers_called

    def test_size_step_handler_called(self):
        app = _make_ui_app()
        state = {"schema_version": 1, "values": {}}
        self._apply(app, state)
        assert "on_size_step_mode_changed" in app._handlers_called

    def test_halftone_size_bounds_are_repaired_after_restore(self):
        app = _make_ui_app()
        state = {
            "schema_version": 1,
            "values": {
                "cell_size_edit": {"kind": "line", "value": "10"},
                "min_size_edit": {"kind": "line", "value": "12"},
                "max_size_edit": {"kind": "line", "value": "15"},
            },
        }
        self._apply(app, state)
        assert app.min_size_edit.text() == "10.0"
        assert app.max_size_edit.text() == "10.0"


# ---------------------------------------------------------------------------
# Tests: view_mode desync fix (Bug #3)
# ---------------------------------------------------------------------------

class TestViewModeDesync:
    """The critical bug: self.view_mode must match the restored combo value."""

    def _apply(self, app, state):
        with patch(
            "app_ui.app.services.ui_state_service._apply_widget_state",
            _apply_widget_state_fake,
        ):
            apply_ui_state(app, state)

    def test_restore_sheet_view_syncs_variable(self):
        """Restoring 'Sheet View' combo must set view_mode = 'Sheet'."""
        app = _make_ui_app()
        assert app.view_mode == "Facade"

        state = {
            "schema_version": 1,
            "values": {
                "view_mode_combo": {
                    "kind": "combo",
                    "text": "Sheet View",
                    "index": 1,
                },
            },
        }
        self._apply(app, state)
        assert app.view_mode == "Sheet", (
            f"view_mode should be 'Sheet' after restoring Sheet View, got '{app.view_mode}'"
        )

    def test_restore_facade_view_keeps_facade(self):
        """Restoring 'Facade View' combo should keep view_mode = 'Facade'."""
        app = _make_ui_app()
        state = {
            "schema_version": 1,
            "values": {
                "view_mode_combo": {
                    "kind": "combo",
                    "text": "Facade View",
                    "index": 0,
                },
            },
        }
        self._apply(app, state)
        assert app.view_mode == "Facade"

    def test_no_state_keeps_default(self):
        """When no state is provided, view_mode stays at default."""
        app = _make_ui_app()
        apply_ui_state(app, None)
        assert app.view_mode == "Facade"


# ---------------------------------------------------------------------------
# Tests: capture / apply roundtrip (using fake implementations)
# ---------------------------------------------------------------------------

class TestCaptureApplyRoundtrip:
    """Ensure capture → apply is lossless for each widget type (using
    our fake implementations that mirror the real Qt logic)."""

    def test_line_edit_roundtrip(self):
        w = FakeLineEdit("42.5")
        captured = _capture_widget_fake(w)
        assert captured is not None
        assert captured["kind"] == "line"
        assert captured["value"] == "42.5"

        w2 = FakeLineEdit("")
        _apply_widget_state_fake(w2, captured)
        assert w2.text() == "42.5"

    def test_combo_roundtrip(self):
        w = FakeComboBox(["A", "B", "C"], 2)
        captured = _capture_widget_fake(w)
        assert captured is not None
        assert captured["kind"] == "combo"
        assert captured["text"] == "C"
        assert captured["index"] == 2

        w2 = FakeComboBox(["A", "B", "C"], 0)
        _apply_widget_state_fake(w2, captured)
        assert w2.currentText() == "C"

    def test_checkbox_roundtrip(self):
        w = FakeCheckBox(True)
        captured = _capture_widget_fake(w)
        assert captured is not None
        assert captured["kind"] == "button"
        assert captured["checked"] is True

        w2 = FakeCheckBox(False)
        _apply_widget_state_fake(w2, captured)
        assert w2.isChecked() is True

    def test_slider_roundtrip(self):
        w = FakeSlider(75)
        captured = _capture_widget_fake(w)
        assert captured is not None
        assert captured["kind"] == "slider"
        assert captured["value"] == 75

        w2 = FakeSlider(0)
        _apply_widget_state_fake(w2, captured)
        assert w2.value() == 75


# ---------------------------------------------------------------------------
# Tests: Nested widget resolution (dual-axis feature pages)
# ---------------------------------------------------------------------------

class TestNestedWidgetResolution:
    """Verify that _resolve_widget correctly navigates the nested
    mount_v_feature_pages / mount_h_feature_pages dicts."""

    def test_resolve_v_hole_diameter(self):
        app = _make_ui_app()
        key = "mount_v_feature_pages.hole.hole_diameter_edit"
        widget = _resolve_widget(app, key)
        assert widget is not None
        assert widget.text() == "8"

    def test_resolve_h_hole_diameter(self):
        app = _make_ui_app()
        key = "mount_h_feature_pages.hole.hole_diameter_edit"
        widget = _resolve_widget(app, key)
        assert widget is not None
        assert widget.text() == "8"

    def test_resolve_nonexistent_returns_none(self):
        app = _make_ui_app()
        key = "mount_v_feature_pages.nonexistent.some_edit"
        widget = _resolve_widget(app, key)
        assert widget is None

    def test_resolve_top_level_attr(self):
        app = _make_ui_app()
        widget = _resolve_widget(app, "view_mode_combo")
        assert widget is not None
        assert isinstance(widget, FakeComboBox)


# ---------------------------------------------------------------------------
# Tests: Edge cases
# ---------------------------------------------------------------------------

class TestStateEdgeCases:

    def test_apply_none_state_is_noop(self):
        app = _make_ui_app()
        apply_ui_state(app, None)  # Should not crash

    def test_apply_empty_values_triggers_handlers(self):
        app = _make_ui_app()
        with patch(
            "app_ui.app.services.ui_state_service._apply_widget_state",
            _apply_widget_state_fake,
        ):
            apply_ui_state(app, {"schema_version": 1, "values": {}})
        # Even with empty values, the post-restore handlers should run
        assert "on_view_mode_changed" in app._handlers_called

    def test_apply_invalid_key_skipped(self):
        app = _make_ui_app()
        state = {
            "schema_version": 1,
            "values": {
                "nonexistent_widget": {"kind": "line", "value": "123"},
            },
        }
        with patch(
            "app_ui.app.services.ui_state_service._apply_widget_state",
            _apply_widget_state_fake,
        ):
            apply_ui_state(app, state)  # Should not crash

    def test_apply_wrong_kind_is_noop(self):
        """Applying a 'combo' payload to a FakeLineEdit should be a no-op."""
        w = FakeLineEdit("50")
        _apply_widget_state_fake(w, {"kind": "combo", "text": "Foo", "index": 0})
        assert w.text() == "50"
