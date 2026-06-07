from __future__ import annotations

import json
from typing import Any

try:
    from PySide6 import QtCore, QtWidgets
except ModuleNotFoundError as exc:
    if getattr(exc, "name", "") != "PySide6":
        raise

    class _SignalBlocker:
        def __init__(self, _widget):
            self._widget = _widget

    class _QtCoreFallback:
        QSignalBlocker = _SignalBlocker

        class QSettings:  # pragma: no cover - typing fallback only
            pass

    class _WidgetBase:
        pass

    class _QtWidgetsFallback:
        QLineEdit = _WidgetBase
        QComboBox = _WidgetBase
        QAbstractButton = _WidgetBase
        QSlider = _WidgetBase
        QSpinBox = _WidgetBase
        QDoubleSpinBox = _WidgetBase
        QListWidget = _WidgetBase

    QtCore = _QtCoreFallback()
    QtWidgets = _QtWidgetsFallback()

STATE_SCHEMA_VERSION = 1
STATE_VERSION_KEY = "ui/state_schema_version"
STATE_PAYLOAD_KEY = "ui/last_state"

_EXCLUDED_ATTRS = {
    "img_path_edit",
    "output_dir_edit",
    "log_text",
}


def _is_supported_widget(widget: Any) -> bool:
    return isinstance(
        widget,
        (
            QtWidgets.QLineEdit,
            QtWidgets.QComboBox,
            QtWidgets.QAbstractButton,
            QtWidgets.QSlider,
            QtWidgets.QSpinBox,
            QtWidgets.QDoubleSpinBox,
            QtWidgets.QListWidget,
        ),
    )


def _capture_widget(widget: Any) -> dict[str, Any] | None:
    if isinstance(widget, QtWidgets.QLineEdit):
        return {"kind": "line", "value": widget.text()}
    if isinstance(widget, QtWidgets.QComboBox):
        return {
            "kind": "combo",
            "text": widget.currentText(),
            "index": int(widget.currentIndex()),
        }
    if isinstance(widget, QtWidgets.QAbstractButton):
        return {"kind": "button", "checked": bool(widget.isChecked())}
    if isinstance(widget, QtWidgets.QSlider):
        return {"kind": "slider", "value": int(widget.value())}
    if isinstance(widget, QtWidgets.QSpinBox):
        return {"kind": "spin_int", "value": int(widget.value())}
    if isinstance(widget, QtWidgets.QDoubleSpinBox):
        return {"kind": "spin_float", "value": float(widget.value())}
    if isinstance(widget, QtWidgets.QListWidget):
        return {"kind": "list_row", "row": int(widget.currentRow())}
    return None


def _apply_widget_state(widget: Any, payload: Any) -> None:
    if not isinstance(payload, dict):
        return
    kind = str(payload.get("kind", "")).strip().lower()
    blocker = QtCore.QSignalBlocker(widget)
    try:
        if kind == "line" and isinstance(widget, QtWidgets.QLineEdit):
            widget.setText(str(payload.get("value", "")))
            return
        if kind == "combo" and isinstance(widget, QtWidgets.QComboBox):
            text = str(payload.get("text", ""))
            idx = int(payload.get("index", -1))
            found = widget.findText(text)
            if found >= 0:
                widget.setCurrentIndex(found)
            elif 0 <= idx < widget.count():
                widget.setCurrentIndex(idx)
            return
        if kind == "button" and isinstance(widget, QtWidgets.QAbstractButton):
            widget.setChecked(bool(payload.get("checked", False)))
            return
        if kind == "slider" and isinstance(widget, QtWidgets.QSlider):
            widget.setValue(int(payload.get("value", widget.value())))
            return
        if kind == "spin_int" and isinstance(widget, QtWidgets.QSpinBox):
            widget.setValue(int(payload.get("value", widget.value())))
            return
        if kind == "spin_float" and isinstance(widget, QtWidgets.QDoubleSpinBox):
            widget.setValue(float(payload.get("value", widget.value())))
            return
        if kind == "list_row" and isinstance(widget, QtWidgets.QListWidget):
            row = int(payload.get("row", widget.currentRow()))
            if widget.count() > 0:
                widget.setCurrentRow(max(0, min(widget.count() - 1, row)))
    finally:
        del blocker


def _iter_state_widgets(app: Any) -> list[tuple[str, Any]]:
    items: list[tuple[str, Any]] = []
    seen: set[int] = set()

    for attr, widget in vars(app).items():
        if attr.startswith("_") or attr in _EXCLUDED_ATTRS:
            continue
        if not _is_supported_widget(widget):
            continue
        wid = id(widget)
        if wid in seen:
            continue
        seen.add(wid)
        items.append((attr, widget))

    # Iterate per-axis feature page dicts.
    # Each dict maps feature_key → {widget_name → widget}.
    for pages_attr in ("mount_v_feature_pages", "mount_h_feature_pages"):
        pages_dict = getattr(app, pages_attr, {})
        if not isinstance(pages_dict, dict):
            continue
        for feature_key, feature_widgets in pages_dict.items():
            if not isinstance(feature_widgets, dict):
                continue
            for widget_key, widget in feature_widgets.items():
                if not _is_supported_widget(widget):
                    continue
                wid = id(widget)
                if wid in seen:
                    continue
                seen.add(wid)
                # Prefix with the pages attr name so keys are globally unique.
                key = f"{pages_attr}.{feature_key}.{widget_key}"
                items.append((key, widget))

    return items


def collect_ui_state(app: Any) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for key, widget in _iter_state_widgets(app):
        payload = _capture_widget(widget)
        if payload is not None:
            values[key] = payload
    return {
        "schema_version": STATE_SCHEMA_VERSION,
        "values": values,
    }


def _resolve_widget(app: Any, key: str) -> Any | None:
    # Per-axis feature page dicts (new dual-axis UI).
    for pages_attr in ("mount_v_feature_pages", "mount_h_feature_pages"):
        prefix = pages_attr + "."
        if key.startswith(prefix):
            rest = key[len(prefix):]
            parts = rest.split(".")
            if len(parts) != 2:
                return None
            feature_key, widget_key = parts
            pages = getattr(app, pages_attr, {})
            if not isinstance(pages, dict):
                return None
            page = pages.get(feature_key)
            if not isinstance(page, dict):
                return None
            return page.get(widget_key)
    return getattr(app, key, None)


def apply_ui_state(app: Any, state: dict[str, Any] | None) -> None:
    if not isinstance(state, dict):
        return
    values = state.get("values", {})
    if not isinstance(values, dict):
        return

    for key, payload in values.items():
        widget = _resolve_widget(app, str(key))
        if widget is None:
            continue
        _apply_widget_state(widget, payload)

    if hasattr(app, "on_size_step_mode_changed") and hasattr(app, "size_step_combo"):
        app.on_size_step_mode_changed(app.size_step_combo.currentText())
    # Sync both axis combos so their QStackedWidgets show the correct page.
    # QSignalBlocker during restore suppresses the normal
    # currentIndexChanged → handler path, so we call them explicitly.
    if hasattr(app, "on_mount_v_feature_changed") and hasattr(app, "mount_v_feature_combo"):
        app.on_mount_v_feature_changed(app.mount_v_feature_combo.currentIndex())
    if hasattr(app, "on_mount_h_feature_changed") and hasattr(app, "mount_h_feature_combo"):
        app.on_mount_h_feature_changed(app.mount_h_feature_combo.currentIndex())
    if hasattr(app, "on_mounting_enabled_changed") and hasattr(app, "mount_enable_checkbox"):
        app.on_mounting_enabled_changed(app.mount_enable_checkbox.isChecked())
    if hasattr(app, "_sync_solid_threshold_controls"):
        app._sync_solid_threshold_controls()
    if hasattr(app, "_sync_halftone_size_bounds"):
        app._sync_halftone_size_bounds()
    if hasattr(app, "_on_preview_zoom_changed") and hasattr(app, "preview_view"):
        app._on_preview_zoom_changed(float(app.preview_view.transform().m11()))
    # Sync view_mode instance variable from the restored combo value.
    # apply_ui_state() uses QSignalBlocker while restoring widgets, which silently
    # suppresses currentIndexChanged → on_view_mode_changed.  Without this explicit
    # call, self.view_mode stays "Facade" even when the combo shows "Sheet View",
    # causing spacing_m to be forced to 0.0 in the preview renderer.
    if hasattr(app, "on_view_mode_changed") and hasattr(app, "view_mode_combo"):
        app.on_view_mode_changed(app.view_mode_combo.currentIndex())


def save_ui_state(settings: QtCore.QSettings, state: dict[str, Any]) -> None:
    settings.setValue(STATE_VERSION_KEY, int(STATE_SCHEMA_VERSION))
    settings.setValue(STATE_PAYLOAD_KEY, state)


def load_ui_state(settings: QtCore.QSettings) -> dict[str, Any] | None:
    version_raw = settings.value(STATE_VERSION_KEY, STATE_SCHEMA_VERSION)
    try:
        version = int(version_raw)
    except Exception:
        version = STATE_SCHEMA_VERSION
    if version != STATE_SCHEMA_VERSION:
        return None

    payload = settings.value(STATE_PAYLOAD_KEY, None)
    if payload is None:
        return None
    if isinstance(payload, dict):
        return payload
    if isinstance(payload, str):
        try:
            decoded = json.loads(payload)
            if isinstance(decoded, dict):
                return decoded
        except Exception:
            return None
    return None


def bind_ui_state_autosave(app: Any, callback) -> int:
    connected = 0
    for _key, widget in _iter_state_widgets(app):
        if isinstance(widget, QtWidgets.QLineEdit):
            widget.textChanged.connect(callback)
            connected += 1
        elif isinstance(widget, QtWidgets.QComboBox):
            widget.currentIndexChanged.connect(callback)
            connected += 1
        elif isinstance(widget, QtWidgets.QAbstractButton):
            widget.toggled.connect(callback)
            connected += 1
        elif isinstance(widget, QtWidgets.QSlider):
            widget.valueChanged.connect(callback)
            connected += 1
        elif isinstance(widget, QtWidgets.QSpinBox):
            widget.valueChanged.connect(callback)
            connected += 1
        elif isinstance(widget, QtWidgets.QDoubleSpinBox):
            widget.valueChanged.connect(callback)
            connected += 1
        elif isinstance(widget, QtWidgets.QListWidget):
            widget.currentRowChanged.connect(callback)
            connected += 1
    return connected
