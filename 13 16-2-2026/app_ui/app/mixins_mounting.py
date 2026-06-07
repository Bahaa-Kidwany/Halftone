from __future__ import annotations

from PySide6 import QtCore, QtWidgets

from panels import MountingSpec
from app_ui.app.services.mounting_service import build_mounting_spec_from_ui


# Ordered list of feature keys for index ↔ key mapping.
# Index 0 = None, 1 = Hole, 2 = Slot, 3 = Tab, 4 = L-Shape Slot.
_V_KEY_ORDER = ["none", "hole", "slot", "tab", "l_slot"]
_H_KEY_ORDER = ["none", "hole", "slot", "tab", "l_slot"]


class MountingMixin:
    _MODE_HINTS = {
        "Balanced": "Fast and predictable. Best for regular architectural perforation patterns.",
        "Smooth Photo": "Smoother photo gradients with less grid texture. Slower and less regular spacing.",
        "Exact Tone": "Best for fixed/discrete tooling. Tone is matched by hole presence/count.",
    }

    # ── Dimension-only page factory ───────────────────────────────────────────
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
            widgets["hole_diameter_edit"] = w
            form.addRow("Hole dia D (mm):", w)

        elif feature_key == "slot":
            ww = QtWidgets.QLineEdit("6")
            wl = QtWidgets.QLineEdit("16")
            widgets["slot_width_edit"]  = ww
            widgets["slot_length_edit"] = wl
            form.addRow("Slot W (mm):", ww)
            form.addRow("Slot L (mm):", wl)

        elif feature_key == "l_slot":
            wlen = QtWidgets.QLineEdit("20")
            wwid = QtWidgets.QLineEdit("12")
            wtrk = QtWidgets.QLineEdit("6")
            widgets["l_slot_length_edit"] = wlen
            widgets["l_slot_width_edit"]  = wwid
            widgets["l_slot_track_edit"]  = wtrk
            form.addRow("L-Length (mm):",    wlen)
            form.addRow("L-Width (mm):",     wwid)
            form.addRow("Track width (mm):", wtrk)

        elif feature_key == "tab":
            ww  = QtWidgets.QLineEdit("12")
            wh  = QtWidgets.QLineEdit("6")
            wi  = QtWidgets.QLineEdit("0")
            widgets["tab_width_edit"]  = ww
            widgets["tab_height_edit"] = wh
            widgets["tab_inset_edit"]  = wi
            form.addRow("Tab width (mm):",  ww)
            form.addRow("Tab height (mm):", wh)
            form.addRow("Tab inset (mm):",  wi)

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
        if not hasattr(self, "mode_select_combo"):
            return
        mode = self.mode_select_combo.currentText().strip() or "Balanced"
        auto_on = bool(self.mode_auto_select_checkbox.isChecked())
        locked = bool(self.mode_lock_checkbox.isChecked())
        self.mode_select_combo.setEnabled(not auto_on or locked)
        self.mode_hint_label.setText(self._MODE_HINTS.get(mode, self._MODE_HINTS["Balanced"]))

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
