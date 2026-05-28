from __future__ import annotations

from PySide6 import QtWidgets

from panels import MountingSpec
from app_ui.app.services.mounting_service import build_mounting_spec_from_ui


class MountingMixin:
    def _create_mount_feature_page(self, feature_key: str):
        page = QtWidgets.QWidget()
        form = QtWidgets.QFormLayout(page)

        reference_combo = QtWidgets.QComboBox()
        reference_combo.addItems(["FLANGE", "GROSS", "NET"])
        reference_combo.setCurrentText("FLANGE")

        side_left = QtWidgets.QCheckBox("L")
        side_right = QtWidgets.QCheckBox("R")
        side_top = QtWidgets.QCheckBox("T")
        side_bottom = QtWidgets.QCheckBox("B")
        side_left.setChecked(True)
        side_right.setChecked(True)
        side_top.setChecked(True)
        side_bottom.setChecked(True)
        sides_row = QtWidgets.QHBoxLayout()
        sides_row.addWidget(side_left)
        sides_row.addWidget(side_right)
        sides_row.addWidget(side_top)
        sides_row.addWidget(side_bottom)
        sides_row.addStretch(1)

        mode_combo = QtWidgets.QComboBox()
        mode_combo.addItems(["Pitch (mm)", "Count (N)"])
        pitch_edit = QtWidgets.QLineEdit("300")
        count_edit = QtWidgets.QLineEdit("4")

        corner_keepout_edit = QtWidgets.QLineEdit("30")
        edge_offset_auto_checkbox = QtWidgets.QCheckBox("Auto edge offset")
        edge_offset_auto_checkbox.setChecked(True)
        edge_offset_edit = QtWidgets.QLineEdit("0")
        edge_offset_edit.setEnabled(False)

        export_mount_checkbox = QtWidgets.QCheckBox("Export MOUNT layer/group")
        export_mount_checkbox.setChecked(True)
        export_mark_checkbox = QtWidgets.QCheckBox("Export MARK layer/group")
        export_mark_checkbox.setChecked(False)

        numbering_checkbox = QtWidgets.QCheckBox("Panel numbering")
        numbering_checkbox.setChecked(False)
        numbering_corner_combo = QtWidgets.QComboBox()
        numbering_corner_combo.addItems(
            [
                "Top Center (Safe)",
                "Bottom Center (Safe)",
                "Left Center (Safe)",
                "Right Center (Safe)",
                "Near Features (Safe)",
                "Top Left",
                "Top Right",
                "Bottom Left",
                "Bottom Right",
            ]
        )
        numbering_corner_combo.setCurrentText("Top Center (Safe)")
        numbering_text_size_edit = QtWidgets.QLineEdit("6")
        numbering_corner_combo.setEnabled(False)
        numbering_text_size_edit.setEnabled(False)

        widgets: dict[str, QtWidgets.QWidget] = {
            "reference_combo": reference_combo,
            "side_left": side_left,
            "side_right": side_right,
            "side_top": side_top,
            "side_bottom": side_bottom,
            "mode_combo": mode_combo,
            "pitch_edit": pitch_edit,
            "count_edit": count_edit,
            "corner_keepout_edit": corner_keepout_edit,
            "edge_offset_auto_checkbox": edge_offset_auto_checkbox,
            "edge_offset_edit": edge_offset_edit,
            "export_mount_checkbox": export_mount_checkbox,
            "export_mark_checkbox": export_mark_checkbox,
            "numbering_checkbox": numbering_checkbox,
            "numbering_corner_combo": numbering_corner_combo,
            "numbering_text_size_edit": numbering_text_size_edit,
        }

        if feature_key == "hole":
            hole_diam_edit = QtWidgets.QLineEdit("8")
            widgets["hole_diameter_edit"] = hole_diam_edit
            form.addRow("Hole dia D (mm):", hole_diam_edit)
        elif feature_key == "slot":
            slot_w_edit = QtWidgets.QLineEdit("6")
            slot_l_edit = QtWidgets.QLineEdit("16")
            widgets["slot_width_edit"] = slot_w_edit
            widgets["slot_length_edit"] = slot_l_edit
            form.addRow("Slot W (mm):", slot_w_edit)
            form.addRow("Slot L (mm):", slot_l_edit)
        elif feature_key == "l_slot":
            l_length_edit = QtWidgets.QLineEdit("20")
            l_width_edit  = QtWidgets.QLineEdit("12")
            l_track_edit  = QtWidgets.QLineEdit("6")
            widgets["l_slot_length_edit"] = l_length_edit
            widgets["l_slot_width_edit"]  = l_width_edit
            widgets["l_slot_track_edit"]  = l_track_edit
            form.addRow("L-Length (mm):",    l_length_edit)
            form.addRow("L-Width (mm):",     l_width_edit)
            form.addRow("Track width (mm):", l_track_edit)
        else:
            tab_w_edit = QtWidgets.QLineEdit("12")
            tab_h_edit = QtWidgets.QLineEdit("6")
            tab_inset_edit = QtWidgets.QLineEdit("0")
            widgets["tab_width_edit"] = tab_w_edit
            widgets["tab_height_edit"] = tab_h_edit
            widgets["tab_inset_edit"] = tab_inset_edit
            form.addRow("Tab width (mm):", tab_w_edit)
            form.addRow("Tab height (mm):", tab_h_edit)
            form.addRow("Tab inset (mm):", tab_inset_edit)

        form.insertRow(0, "Reference:", reference_combo)
        form.insertRow(1, "Sides:", sides_row)
        form.insertRow(2, "Placement:", mode_combo)
        form.insertRow(3, "Pitch (mm):", pitch_edit)
        form.insertRow(4, "Count (N):", count_edit)
        form.insertRow(5, "Corner keepout (mm):", corner_keepout_edit)
        form.insertRow(6, edge_offset_auto_checkbox)
        form.insertRow(7, "Edge offset (mm):", edge_offset_edit)
        form.addRow(export_mount_checkbox)
        form.addRow(export_mark_checkbox)
        form.addRow(numbering_checkbox)
        form.addRow("Numbering position:", numbering_corner_combo)
        form.addRow("Text size (mm):", numbering_text_size_edit)

        mode_combo.currentTextChanged.connect(
            lambda _text, k=feature_key: self._on_mount_page_mode_changed(k)
        )
        edge_offset_auto_checkbox.toggled.connect(
            lambda _checked, k=feature_key: self._on_mount_page_offset_auto_changed(k)
        )
        numbering_checkbox.toggled.connect(
            lambda _checked, k=feature_key: self._on_mount_page_numbering_changed(k)
        )

        self._apply_mount_page_dynamic_state(feature_key)
        return page, widgets

    def _current_mount_feature_key(self) -> str:
        text = self.mount_feature_type_combo.currentText().strip().lower()
        if text.startswith("slot"):
            return "slot"
        if text.startswith("tab"):
            return "tab"
        if "l-shape" in text or text == "l_slot":
            return "l_slot"
        return "hole"

    def on_mount_feature_type_changed(self, index: int):
        self.mount_feature_stack.setCurrentIndex(index)
        self._apply_mount_page_dynamic_state(self._current_mount_feature_key())

    def _on_mount_page_mode_changed(self, feature_key: str):
        self._apply_mount_page_dynamic_state(feature_key)

    def _on_mount_page_offset_auto_changed(self, feature_key: str):
        self._apply_mount_page_dynamic_state(feature_key)

    def _on_mount_page_numbering_changed(self, feature_key: str):
        self._apply_mount_page_dynamic_state(feature_key)

    def _apply_mount_page_dynamic_state(self, feature_key: str):
        if not hasattr(self, "mount_feature_pages"):
            return
        page = self.mount_feature_pages.get(feature_key)
        if not page:
            return

        enabled = self.mount_enable_checkbox.isChecked()
        pitch_mode = "Pitch" in page["mode_combo"].currentText()  # type: ignore
        page["pitch_edit"].setEnabled(enabled and pitch_mode)
        page["count_edit"].setEnabled(enabled and not pitch_mode)

        auto_offset = page["edge_offset_auto_checkbox"].isChecked()  # type: ignore
        page["edge_offset_edit"].setEnabled(enabled and not auto_offset)

        numbering_on = page["numbering_checkbox"].isChecked()  # type: ignore
        page["numbering_corner_combo"].setEnabled(enabled and numbering_on)
        page["numbering_text_size_edit"].setEnabled(enabled and numbering_on)

    def on_solid_threshold_changed(self, value: int):
        t = value / 100.0
        self.solid_threshold_label.setText(f"Solid threshold: {t:.2f}")

    def on_size_step_mode_changed(self, text: str):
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

    def on_mounting_mode_changed(self, text: str):
        # Backward-compat callback (current page only).
        self._apply_mount_page_dynamic_state(self._current_mount_feature_key())

    def on_mounting_offset_auto_changed(self, checked: bool):
        # Backward-compat callback (current page only).
        self._apply_mount_page_dynamic_state(self._current_mount_feature_key())

    def on_mounting_numbering_changed(self, checked: bool):
        # Backward-compat callback (current page only).
        self._apply_mount_page_dynamic_state(self._current_mount_feature_key())

    def on_mounting_enabled_changed(self, checked: bool):
        self.mount_feature_type_combo.setEnabled(checked)
        self.mount_feature_stack.setEnabled(checked)
        for key in self.mount_feature_pages:
            self._apply_mount_page_dynamic_state(key)

    def _build_mounting_spec(self) -> MountingSpec:
        return build_mounting_spec_from_ui(self)

