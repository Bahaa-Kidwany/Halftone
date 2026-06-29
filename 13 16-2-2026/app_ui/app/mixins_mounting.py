from __future__ import annotations

from PySide6 import QtCore, QtWidgets

from panels import MountingSpec
from app_ui.app.services.mounting_service import (
    build_mounting_spec_from_ui,
    evaluate_mounting_value,
)


# Ordered list of feature keys for index ↔ key mapping.
# Index 0 = None, 1 = Hole, 2 = Slot, 3 = Tab, 4 = L-Shape Slot.
_V_KEY_ORDER = ["none", "hole", "slot", "tab", "l_slot"]
_H_KEY_ORDER = ["none", "hole", "slot", "tab", "l_slot"]


class MountingMixin:
    def _set_mounting_focus_request(
        self,
        axis: str = "any",
        measurement: str | None = None,
        *,
        refresh_preview: bool = True,
    ) -> None:
        if hasattr(self, "mount_enable_checkbox") and not self.mount_enable_checkbox.isChecked():
            return
        self._mounting_focus_request = {
            "axis": str(axis or "any"),
            "measurement": measurement,
        }
        if refresh_preview and hasattr(self, "_request_live_preview_update"):
            self._request_live_preview_update()

    def _focus_mounting_widget(self, widget: QtWidgets.QWidget) -> None:
        meta = getattr(self, "_mounting_focus_widget_meta", {}).get(widget)
        if not meta:
            return
        self._set_mounting_focus_request(
            meta.get("axis", "any"),
            meta.get("measurement"),
            refresh_preview=True,
        )

    def eventFilter(self, watched, event):
        if hasattr(self, "_mounting_focus_widget_meta") and watched in self._mounting_focus_widget_meta:
            if event.type() in (
                QtCore.QEvent.Type.FocusIn,
                QtCore.QEvent.Type.MouseButtonPress,
            ):
                self._focus_mounting_widget(watched)
        try:
            return super().eventFilter(watched, event)
        except AttributeError:
            return False

    def _register_mounting_focus_widget(
        self,
        widget: QtWidgets.QWidget | None,
        *,
        axis: str,
        measurement: str | None = None,
    ) -> None:
        if widget is None:
            return
        if not hasattr(self, "_mounting_focus_widget_meta"):
            self._mounting_focus_widget_meta = {}
        self._mounting_focus_widget_meta[widget] = {
            "axis": axis,
            "measurement": measurement,
        }
        widget.installEventFilter(self)
        if isinstance(widget, QtWidgets.QLineEdit):
            widget.textEdited.connect(
                lambda _text="", w=widget: self._focus_mounting_widget(w)
            )
        elif isinstance(widget, QtWidgets.QComboBox):
            widget.currentIndexChanged.connect(
                lambda _index=0, w=widget: self._focus_mounting_widget(w)
            )
        elif isinstance(widget, QtWidgets.QAbstractButton):
            widget.toggled.connect(
                lambda _checked=False, w=widget: self._focus_mounting_widget(w)
            )

    def _wire_mounting_focus_controls(self) -> None:
        for widget in (
            getattr(self, "mount_v_feature_combo", None),
            getattr(self, "mount_v_mode_combo", None),
            getattr(self, "mount_v_pitch_edit", None),
            getattr(self, "mount_v_count_edit", None),
        ):
            self._register_mounting_focus_widget(widget, axis="v")

        v_pages = getattr(self, "mount_v_feature_pages", {})
        for key, measurement in (
            ("hole_diameter_edit", "hole_diameter"),
            ("slot_width_edit", "slot_width"),
            ("slot_length_edit", "slot_length"),
            ("tab_width_edit", "tab_width"),
            ("tab_height_edit", "tab_length"),
            ("tab_inset_edit", "tab_inset"),
            ("l_slot_width_edit", "l_slot_width"),
            ("l_slot_length_edit", "l_slot_length"),
            ("l_slot_track_edit", "l_slot_track"),
        ):
            for page in v_pages.values():
                self._register_mounting_focus_widget(page.get(key), axis="v", measurement=measurement)

        for widget in (
            getattr(self, "mount_h_feature_combo", None),
            getattr(self, "mount_h_mode_combo", None),
            getattr(self, "mount_h_pitch_edit", None),
            getattr(self, "mount_h_count_edit", None),
        ):
            self._register_mounting_focus_widget(widget, axis="h")

        h_pages = getattr(self, "mount_h_feature_pages", {})
        for key, measurement in (
            ("hole_diameter_edit", "hole_diameter"),
            ("slot_width_edit", "slot_width"),
            ("slot_length_edit", "slot_length"),
            ("tab_width_edit", "tab_width"),
            ("tab_height_edit", "tab_length"),
            ("tab_inset_edit", "tab_inset"),
            ("l_slot_width_edit", "l_slot_width"),
            ("l_slot_length_edit", "l_slot_length"),
            ("l_slot_track_edit", "l_slot_track"),
        ):
            for page in h_pages.values():
                self._register_mounting_focus_widget(page.get(key), axis="h", measurement=measurement)

        for widget in (
            getattr(self, "mount_reference_combo", None),
            getattr(self, "mount_side_left", None),
            getattr(self, "mount_side_right", None),
            getattr(self, "mount_side_top", None),
            getattr(self, "mount_side_bottom", None),
            getattr(self, "mount_corner_keepout_edit", None),
            getattr(self, "mount_edge_offset_auto_checkbox", None),
            getattr(self, "mount_edge_offset_edit", None),
            getattr(self, "mount_export_mount_checkbox", None),
            getattr(self, "mount_export_mark_checkbox", None),
            getattr(self, "mount_numbering_checkbox", None),
            getattr(self, "mount_numbering_corner_combo", None),
            getattr(self, "mount_numbering_text_size_edit", None),
            getattr(self, "ec_top_edit", None),
            getattr(self, "ec_bottom_edit", None),
            getattr(self, "ec_left_edit", None),
            getattr(self, "ec_right_edit", None),
        ):
            self._register_mounting_focus_widget(widget, axis="any")

    def _format_mounting_mm(self, value_mm: float) -> str:
        formatted = f"{float(value_mm):.3f}".rstrip("0").rstrip(".")
        return formatted or "0"

    def _ensure_mount_validation_state(self) -> None:
        if not hasattr(self, "_mount_validation_meta"):
            self._mount_validation_meta = {}
        if not hasattr(self, "_mount_validation_labels"):
            self._mount_validation_labels = {}
        if not hasattr(self, "_mount_validation_last_valid"):
            self._mount_validation_last_valid = {}

    def _make_mount_note_label(self) -> QtWidgets.QLabel:
        label = QtWidgets.QLabel("")
        label.setWordWrap(True)
        label.setVisible(False)
        label.setStyleSheet("QLabel { color: #C62828; font-size: 11px; }")
        return label

    def _register_mount_validation(
        self,
        edit: QtWidgets.QLineEdit,
        *,
        rule: str,
        label: QtWidgets.QLabel,
        field_name: str,
        unit: str = "mm",
        peers: dict[str, QtWidgets.QLineEdit] | None = None,
    ) -> None:
        self._ensure_mount_validation_state()
        self._mount_validation_meta[edit] = {
            "rule": rule,
            "field_name": field_name,
            "unit": unit,
            "peers": peers or {},
        }
        self._mount_validation_labels[edit] = label
        self._mount_validation_last_valid[edit] = edit.text().strip() or "0"
        edit.textChanged.connect(
            lambda _text="", current_edit=edit: self._refresh_mount_validation_state(
                current_edit,
                commit=False,
            )
        )
        edit.editingFinished.connect(
            lambda current_edit=edit: self._refresh_mount_validation_state(
                current_edit,
                commit=True,
            )
        )

    def _set_mount_note(self, edit: QtWidgets.QLineEdit, message: str = "") -> None:
        self._ensure_mount_validation_state()
        note = self._mount_validation_labels.get(edit)
        if note is None:
            return
        if message:
            note.setText(message)
            note.setVisible(True)
            edit.setStyleSheet("QLineEdit { border: 1px solid #C62828; }")
        else:
            note.clear()
            note.setVisible(False)
            edit.setStyleSheet("")

    def _mount_validation_fallback(self, edit: QtWidgets.QLineEdit) -> str:
        self._ensure_mount_validation_state()
        return str(self._mount_validation_last_valid.get(edit, edit.text().strip() or "0"))

    def _mount_peer_values(self, edit: QtWidgets.QLineEdit) -> dict[str, float]:
        self._ensure_mount_validation_state()
        meta = self._mount_validation_meta.get(edit, {})
        peers = meta.get("peers", {})
        values: dict[str, float] = {}
        for key, peer in peers.items():
            try:
                values[key] = float(peer.text().strip())
            except Exception:
                continue
        return values

    def _mount_validation_message(
        self,
        edit: QtWidgets.QLineEdit,
        reason: str,
        nearest_value_mm: float,
    ) -> str:
        meta = self._mount_validation_meta.get(edit, {})
        unit = meta.get("unit", "mm")
        field_name = meta.get("field_name", "This value")
        nearest_text = self._format_mounting_mm(nearest_value_mm)
        return f"{field_name} {reason}. Nearest working number: {nearest_text} {unit}."

    def _refresh_mount_validation_state(
        self,
        edit: QtWidgets.QLineEdit,
        *,
        commit: bool,
    ) -> bool:
        self._ensure_mount_validation_state()
        text = edit.text().strip()
        if not text:
            fallback_text = self._mount_validation_fallback(edit)
            fallback_value = float(fallback_text)
            self._set_mount_note(
                edit,
                self._mount_validation_message(edit, "must be a number", fallback_value),
            )
            if commit:
                edit.setText(self._format_mounting_mm(fallback_value))
                self._set_mount_note(edit, "")
            return False

        try:
            value_mm = float(text)
        except Exception:
            fallback_text = self._mount_validation_fallback(edit)
            fallback_value = float(fallback_text)
            self._set_mount_note(
                edit,
                self._mount_validation_message(edit, "must be a number", fallback_value),
            )
            if commit:
                edit.setText(self._format_mounting_mm(fallback_value))
                self._set_mount_note(edit, "")
            return False

        meta = self._mount_validation_meta.get(edit)
        if meta is None:
            return True

        advice = evaluate_mounting_value(
            str(meta["rule"]),
            value_mm,
            peers_mm=self._mount_peer_values(edit),
        )
        if advice.valid:
            self._mount_validation_last_valid[edit] = self._format_mounting_mm(advice.nearest_value_mm)
            self._set_mount_note(edit, "")
            return True

        self._set_mount_note(
            edit,
            self._mount_validation_message(edit, advice.reason, advice.nearest_value_mm),
        )
        if commit:
            edit.setText(self._format_mounting_mm(advice.nearest_value_mm))
            self._mount_validation_last_valid[edit] = self._format_mounting_mm(advice.nearest_value_mm)
            self._set_mount_note(edit, "")
        return False
    # ── Dimension-only page factory ───────────────────────────────────────────
    def _initialize_mount_validation_for(
        self,
        edit: QtWidgets.QLineEdit,
        *,
        rule: str,
        field_name: str,
    ) -> QtWidgets.QLabel:
        note = self._make_mount_note_label()
        self._register_mount_validation(
            edit,
            rule=rule,
            label=note,
            field_name=field_name,
        )
        return note

    def _refresh_all_mount_validation_states(self) -> None:
        self._ensure_mount_validation_state()
        for edit in list(self._mount_validation_meta.keys()):
            self._refresh_mount_validation_state(edit, commit=False)

    def _create_mount_dim_page(self, feature_key: str):
        """Return (page_widget, widgets_dict) containing ONLY the dimension
        inputs for the given feature type.  Shared settings (reference, sides,
        placement, keepout, offset, numbering, export) live in dedicated
        self.mount_* widgets created by _build_tab_mounting().
        An empty page + empty dict is returned for feature_key == "none".
        """
        page = QtWidgets.QWidget()
        form = QtWidgets.QFormLayout(page)
        widgets: dict[str, QtWidgets.QWidget] = {}

        if feature_key == "hole":
            w = QtWidgets.QLineEdit("8")
            note = self._make_mount_note_label()
            widgets["hole_diameter_edit"] = w
            form.addRow("Hole dia D (mm):", w)
            form.addRow("", note)
            self._register_mount_validation(
                w,
                rule="positive",
                label=note,
                field_name="Hole diameter",
            )

        elif feature_key == "slot":
            ww = QtWidgets.QLineEdit("6")
            wl = QtWidgets.QLineEdit("16")
            note_w = self._make_mount_note_label()
            note_l = self._make_mount_note_label()
            widgets["slot_width_edit"]  = ww
            widgets["slot_length_edit"] = wl
            form.addRow("Slot W (mm):", ww)
            form.addRow("", note_w)
            form.addRow("Slot L (mm):", wl)
            form.addRow("", note_l)
            self._register_mount_validation(
                ww,
                rule="slot_width",
                label=note_w,
                field_name="Slot width",
                peers={"length": wl},
            )
            self._register_mount_validation(
                wl,
                rule="slot_length",
                label=note_l,
                field_name="Slot length",
                peers={"width": ww},
            )

        elif feature_key == "l_slot":
            wlen = QtWidgets.QLineEdit("20")
            wwid = QtWidgets.QLineEdit("12")
            wtrk = QtWidgets.QLineEdit("6")
            note_len = self._make_mount_note_label()
            note_wid = self._make_mount_note_label()
            note_trk = self._make_mount_note_label()
            widgets["l_slot_length_edit"] = wlen
            widgets["l_slot_width_edit"]  = wwid
            widgets["l_slot_track_edit"]  = wtrk
            form.addRow("L-Length (mm):",    wlen)
            form.addRow("", note_len)
            form.addRow("L-Width (mm):",     wwid)
            form.addRow("", note_wid)
            form.addRow("Track width (mm):", wtrk)
            form.addRow("", note_trk)
            self._register_mount_validation(
                wlen,
                rule="l_slot_length",
                label=note_len,
                field_name="L-Length",
                peers={"track": wtrk},
            )
            self._register_mount_validation(
                wwid,
                rule="l_slot_width",
                label=note_wid,
                field_name="L-Width",
                peers={"track": wtrk},
            )
            self._register_mount_validation(
                wtrk,
                rule="l_slot_track",
                label=note_trk,
                field_name="Track width",
                peers={"length": wlen, "width": wwid},
            )

        elif feature_key == "tab":
            ww  = QtWidgets.QLineEdit("12")
            wh  = QtWidgets.QLineEdit("6")
            wi  = QtWidgets.QLineEdit("0")
            note_w = self._make_mount_note_label()
            note_h = self._make_mount_note_label()
            note_i = self._make_mount_note_label()
            widgets["tab_width_edit"]  = ww
            widgets["tab_height_edit"] = wh
            widgets["tab_inset_edit"]  = wi
            form.addRow("Tab width (mm):",  ww)
            form.addRow("", note_w)
            form.addRow("Tab height (mm):", wh)
            form.addRow("", note_h)
            form.addRow("Tab inset (mm):",  wi)
            form.addRow("", note_i)
            self._register_mount_validation(
                ww,
                rule="positive",
                label=note_w,
                field_name="Tab width",
            )
            self._register_mount_validation(
                wh,
                rule="positive",
                label=note_h,
                field_name="Tab height",
            )
            self._register_mount_validation(
                wi,
                rule="non_negative",
                label=note_i,
                field_name="Tab inset",
            )

        # "none" → empty page, empty dict — intentional fall-through
        return page, widgets

    # ── Feature-key helpers ───────────────────────────────────────────────────
    @staticmethod
    def _text_to_feature_key(text: str) -> str:
        t = text.strip().lower()
        if t == "none":
            return "none"
        if t.startswith("hole"):
            return "hole"
        if t.startswith("slot"):
            return "slot"
        if t.startswith("tab"):
            return "tab"
        if "l-shape" in t or t == "l_slot":
            return "l_slot"
        return "none"

    def _current_mount_v_feature_key(self) -> str:
        return self._text_to_feature_key(self.mount_v_feature_combo.currentText())

    def _current_mount_h_feature_key(self) -> str:
        return self._text_to_feature_key(self.mount_h_feature_combo.currentText())

    # ── Axis-combo change handlers ────────────────────────────────────────────
    def on_mount_v_feature_changed(self, index: int) -> None:
        key = self._current_mount_v_feature_key()
        stack_idx = _V_KEY_ORDER.index(key)
        self.mount_v_feature_stack.setCurrentIndex(stack_idx)

    def on_mount_h_feature_changed(self, index: int) -> None:
        key = self._current_mount_h_feature_key()
        stack_idx = _H_KEY_ORDER.index(key)
        self.mount_h_feature_stack.setCurrentIndex(stack_idx)

    # ── Dynamic-state helpers ─────────────────────────────────────────────────
    def _apply_mount_v_axis_state(self) -> None:
        """Enable/disable Pitch vs Count inputs for the vertical axis."""
        if not hasattr(self, "mount_v_mode_combo"):
            return
        enabled = self.mount_enable_checkbox.isChecked()
        pitch_mode = "Pitch" in self.mount_v_mode_combo.currentText()
        self.mount_v_pitch_edit.setEnabled(enabled and pitch_mode)
        self.mount_v_count_edit.setEnabled(enabled and not pitch_mode)

    def _apply_mount_h_axis_state(self) -> None:
        """Enable/disable Pitch vs Count inputs for the horizontal axis."""
        if not hasattr(self, "mount_h_mode_combo"):
            return
        enabled = self.mount_enable_checkbox.isChecked()
        pitch_mode = "Pitch" in self.mount_h_mode_combo.currentText()
        self.mount_h_pitch_edit.setEnabled(enabled and pitch_mode)
        self.mount_h_count_edit.setEnabled(enabled and not pitch_mode)

    def _apply_mount_shared_state(self) -> None:
        """Enable/disable edge-offset and numbering detail widgets."""
        if not hasattr(self, "mount_edge_offset_auto_checkbox"):
            return
        enabled = self.mount_enable_checkbox.isChecked()
        auto_off = self.mount_edge_offset_auto_checkbox.isChecked()
        self.mount_edge_offset_edit.setEnabled(enabled and not auto_off)
        num_on = self.mount_numbering_checkbox.isChecked()
        self.mount_numbering_corner_combo.setEnabled(enabled and num_on)
        self.mount_numbering_text_size_edit.setEnabled(enabled and num_on)

    # ── Global enable/disable ─────────────────────────────────────────────────
    def on_mounting_enabled_changed(self, checked: bool) -> None:
        for attr in (
            "mount_v_feature_combo", "mount_v_feature_stack",
            "mount_v_mode_combo",
            "mount_h_feature_combo", "mount_h_feature_stack",
            "mount_h_mode_combo",
            "mount_reference_combo",
            "mount_side_left", "mount_side_right",
            "mount_side_top", "mount_side_bottom",
            "mount_corner_keepout_edit",
            "mount_edge_offset_auto_checkbox",
            "mount_export_mount_checkbox",
            "mount_export_mark_checkbox",
            "mount_numbering_checkbox",
        ):
            w = getattr(self, attr, None)
            if w is not None:
                w.setEnabled(checked)
        self._apply_mount_v_axis_state()
        self._apply_mount_h_axis_state()
        self._apply_mount_shared_state()

    # ── Misc mixin callbacks used by other parts of the app ───────────────────
    def on_solid_threshold_changed(self, value: int) -> None:
        t = max(0.0, min(1.0, float(value) / 100.0))
        if hasattr(self, "solid_threshold_spinbox"):
            blocker = QtCore.QSignalBlocker(self.solid_threshold_spinbox)
            try:
                self.solid_threshold_spinbox.setValue(t)
            finally:
                del blocker
        if hasattr(self, "solid_threshold_label"):
            self.solid_threshold_label.setText(f"{t:.2f}")

    def on_solid_threshold_spinbox_changed(self, value: float) -> None:
        t = max(0.0, min(1.0, float(value)))
        if hasattr(self, "solid_threshold_slider"):
            blocker = QtCore.QSignalBlocker(self.solid_threshold_slider)
            try:
                self.solid_threshold_slider.setValue(int(round(t * 100.0)))
            finally:
                del blocker
        if hasattr(self, "solid_threshold_label"):
            self.solid_threshold_label.setText(f"{t:.2f}")

    def on_size_step_mode_changed(self, text: str) -> None:
        is_custom = "Custom" in text
        self.size_step_custom_edit.setEnabled(is_custom)

    def _parse_size_step_mm(self) -> float:
        size_step_text = self.size_step_combo.currentText()
        if "1.0" in size_step_text:
            return 1.0
        if "2.0" in size_step_text:
            return 2.0
        if "Custom" in size_step_text:
            value = self._f(self.size_step_custom_edit, "Custom size step (mm)")
            if value <= 0:
                raise ValueError("Custom size step must be greater than 0.")
            return value
        return 0.0  # Free (no quantization)

    def _build_mounting_spec(self) -> MountingSpec:
        return build_mounting_spec_from_ui(self)

    def _apply_mode_controls_state(self) -> None:
        safety_on = bool(getattr(self, "safety_enable_checkbox", None).isChecked()) if hasattr(self, "safety_enable_checkbox") else False
        for attr in (
            "safety_policy_combo",
            "safety_min_web_edit",
            "safety_mount_keepout_edit",
            "safety_max_open_ratio_edit",
            "safety_kerf_edit",
        ):
            w = getattr(self, attr, None)
            if w is not None:
                w.setEnabled(safety_on)
