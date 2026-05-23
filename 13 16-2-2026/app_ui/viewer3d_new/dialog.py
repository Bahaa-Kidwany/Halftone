from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6 import QtCore, QtGui, QtWidgets

from .canvas import InstallationCanvas
from .contracts import ScenePacket
from .hud import InstallationHud
from .material_library import get_material_presets


def _scene_packet_from_dict(data: dict[str, Any] | None) -> ScenePacket:
    if not isinstance(data, dict):
        return ScenePacket()
    panel_boxes = list(data.get("panel_boxes", []))
    hole_instances = list(data.get("hole_instances", []))
    panel_mat_ids = list(data.get("panel_mat_ids", []))
    panel_layout_rc = list(data.get("panel_layout_rc", []))
    panel_fold_meta = list(data.get("panel_fold_meta", []))
    return ScenePacket(
        panel_boxes=panel_boxes,
        hole_instances=hole_instances,
        panel_mat_ids=panel_mat_ids,
        panel_layout_rc=panel_layout_rc,
        panel_fold_meta=panel_fold_meta,
        total_panels=int(data.get("total_panels", 0)),
        total_holes=int(data.get("total_holes", 0)),
        thickness_m=float(data.get("thickness_m", 0.002)),
        project_spacing_m=float(data.get("project_spacing_m", 0.0)),
        layout_mode=str(data.get("layout_mode", "installation_zero_gap")),
        panel_cols=int(data.get("panel_cols", 0)),
        panel_rows=int(data.get("panel_rows", 0)),
    )


CONTROL_MIN_H = 30
CONTROL_PREF_H = 34
ROW_SPACING = 6
COL_SPACING = 8
RESP_WIDE = 1280
RESP_MEDIUM = 980


class InstallationViewDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("3D Installation View")
        self.setWindowFlags(
            QtCore.Qt.WindowType.Window
            | QtCore.Qt.WindowType.WindowMinimizeButtonHint
            | QtCore.Qt.WindowType.WindowMaximizeButtonHint
            | QtCore.Qt.WindowType.WindowCloseButtonHint
        )

        self._settings = QtCore.QSettings("NestingHyperHalftone", "NestingHyperHalftone")
        self._scene_zero = ScenePacket()
        self._color_override = QtGui.QColor()
        self._material_presets = get_material_presets()
        self._fallback_msg_timer = QtCore.QTimer(self)
        self._fallback_msg_timer.setSingleShot(True)
        self._fallback_msg_timer.timeout.connect(lambda: self.loading_label.setVisible(False))
        self._build_ui()
        self._build_more_menu()
        self._connect_signals()
        self._restore_ui_settings()
        self._apply_responsive_layout()
        self.setMinimumSize(640, 420)
        self._apply_initial_geometry()

    def _build_ui(self) -> None:
        root = QtWidgets.QVBoxLayout(self)
        root.setSizeConstraint(QtWidgets.QLayout.SizeConstraint.SetNoConstraint)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(ROW_SPACING)

        self.top_bar = QtWidgets.QWidget(self)
        self.top_bar.setMinimumHeight(38)
        self.top_bar.setMaximumHeight(44)
        self.top_layout = QtWidgets.QHBoxLayout(self.top_bar)
        self.top_layout.setContentsMargins(0, 0, 0, 0)
        self.top_layout.setSpacing(COL_SPACING)

        self.view_label = QtWidgets.QLabel("Installation", self.top_bar)
        self.view_label.setObjectName("statusMono")
        self.view_label.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Minimum,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )

        self.lbl_camera = QtWidgets.QLabel("Camera", self.top_bar)
        self.camera_combo = QtWidgets.QComboBox(self.top_bar)
        self.camera_combo.addItems(["Facade Front", "Orbit 360"])
        self.camera_combo.setToolTip("Orbit 360: Shift + Left Drag = Roll")

        self.lbl_zoom = QtWidgets.QLabel("Zoom", self.top_bar)
        self.zoom_slider = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal, self.top_bar)
        self.zoom_slider.setRange(5, 20000)
        self.zoom_slider.setValue(100)
        self.zoom_slider.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )

        self.reset_cam_btn = QtWidgets.QPushButton("Reset Cam", self.top_bar)

        self.lbl_material = QtWidgets.QLabel("Material", self.top_bar)
        self.material_combo = QtWidgets.QComboBox(self.top_bar)
        for preset in self._material_presets:
            self.material_combo.addItem(preset.display_name, preset.material_id)

        self.color_btn = QtWidgets.QPushButton("Custom", self.top_bar)
        self.color_btn.setCheckable(True)

        self.lbl_thickness = QtWidgets.QLabel("Thickness", self.top_bar)
        self.thickness_spin = QtWidgets.QDoubleSpinBox(self.top_bar)
        self.thickness_spin.setRange(0.1, 20.0)
        self.thickness_spin.setSingleStep(0.1)
        self.thickness_spin.setDecimals(2)
        self.thickness_spin.setValue(2.0)
        self.thickness_spin.setSuffix(" mm")

        self.lbl_offset = QtWidgets.QLabel("Offset", self.top_bar)
        self.offset_spin = QtWidgets.QDoubleSpinBox(self.top_bar)
        self.offset_spin.setRange(-5.0, 5.0)
        self.offset_spin.setSingleStep(0.05)
        self.offset_spin.setDecimals(2)
        self.offset_spin.setValue(0.0)
        self.offset_spin.setSuffix(" mm")

        self.lbl_back_lip_gap = QtWidgets.QLabel("Back Gap", self.top_bar)
        self.back_lip_gap_spin = QtWidgets.QDoubleSpinBox(self.top_bar)
        self.back_lip_gap_spin.setRange(0.0, 10.0)
        self.back_lip_gap_spin.setSingleStep(0.1)
        self.back_lip_gap_spin.setDecimals(2)
        self.back_lip_gap_spin.setValue(2.0)
        self.back_lip_gap_spin.setSuffix(" mm")

        self.capture_btn = QtWidgets.QPushButton("Capture", self.top_bar)
        self.more_btn = QtWidgets.QToolButton(self.top_bar)
        self.more_btn.setText("More")
        self.more_btn.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
        self.more_btn.setVisible(False)

        self._set_control_heights()

        self.top_layout.addWidget(self.view_label)
        self.top_layout.addWidget(self.lbl_camera)
        self.top_layout.addWidget(self.camera_combo)
        self.top_layout.addWidget(self.lbl_zoom)
        self.top_layout.addWidget(self.zoom_slider, 1)
        self.top_layout.addWidget(self.reset_cam_btn)
        self.top_layout.addWidget(self.lbl_material)
        self.top_layout.addWidget(self.material_combo)
        self.top_layout.addWidget(self.color_btn)
        self.top_layout.addWidget(self.lbl_thickness)
        self.top_layout.addWidget(self.thickness_spin)
        self.top_layout.addWidget(self.lbl_offset)
        self.top_layout.addWidget(self.offset_spin)
        self.top_layout.addWidget(self.lbl_back_lip_gap)
        self.top_layout.addWidget(self.back_lip_gap_spin)
        self.top_layout.addWidget(self.capture_btn)
        self.top_layout.addWidget(self.more_btn)
        root.addWidget(self.top_bar, 0)

        self.hud = InstallationHud(self)
        root.addWidget(self.hud, 0)

        self.loading_label = QtWidgets.QLabel("Loading 3D scene...", self)
        self.loading_label.setObjectName("warningLabel")
        root.addWidget(self.loading_label, 0)

        self.canvas = InstallationCanvas(self)
        self.canvas.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Expanding,
        )
        root.addWidget(self.canvas, 1)

    def _set_control_heights(self) -> None:
        controls = [
            self.camera_combo,
            self.zoom_slider,
            self.reset_cam_btn,
            self.material_combo,
            self.color_btn,
            self.thickness_spin,
            self.offset_spin,
            self.back_lip_gap_spin,
            self.capture_btn,
            self.more_btn,
        ]
        for ctrl in controls:
            ctrl.setMinimumHeight(CONTROL_MIN_H)
            ctrl.setMaximumHeight(CONTROL_PREF_H)

    def _build_more_menu(self) -> None:
        menu = QtWidgets.QMenu(self.more_btn)
        self.more_action_capture = menu.addAction("Capture Snapshot")
        self.more_action_capture.triggered.connect(self._capture)

        self.more_action_color = menu.addAction("Custom Color")
        self.more_action_color.setCheckable(True)
        self.more_action_color.toggled.connect(self._toggle_color_from_more)

        menu.addSeparator()
        self.more_action_thickness = menu.addAction("Set Thickness...")
        self.more_action_thickness.triggered.connect(self._set_thickness_from_more)
        self.more_action_offset = menu.addAction("Set Offset...")
        self.more_action_offset.triggered.connect(self._set_offset_from_more)
        self.more_action_back_lip_gap = menu.addAction("Set Back Lip Gap...")
        self.more_action_back_lip_gap.triggered.connect(self._set_back_lip_gap_from_more)
        menu.aboutToShow.connect(self._sync_more_menu)

        self.more_btn.setMenu(menu)
        self.more_menu = menu

    def _connect_signals(self) -> None:
        self.material_combo.currentIndexChanged.connect(self._on_material_changed)
        self.camera_combo.currentTextChanged.connect(self.canvas.set_camera_mode)
        self.zoom_slider.valueChanged.connect(lambda v: self.canvas.set_zoom_factor(v / 100.0))
        self.canvas.zoomChanged.connect(self._on_canvas_zoom_changed)
        self.color_btn.clicked.connect(self._on_color_clicked)
        self.thickness_spin.valueChanged.connect(self.canvas.set_global_thickness_mm)
        self.offset_spin.valueChanged.connect(self.canvas.set_material_offset_mm)
        self.back_lip_gap_spin.valueChanged.connect(self.canvas.set_back_lip_gap_mm)
        self.reset_cam_btn.clicked.connect(self.canvas.reset_camera)
        self.capture_btn.clicked.connect(self._capture)
        self.canvas.statsChanged.connect(self.hud.apply_stats)
        self.canvas.rendererReady.connect(self._on_renderer_ready)
        self.canvas.rendererFailed.connect(self._on_renderer_failed)
        self.hud.expandedChanged.connect(self._on_hud_expanded_changed)

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:
        geom = self.saveGeometry()
        self._settings.setValue("ui/3d_dialog_geometry_v2", geom)
        self._settings.setValue("ui/3d_dialog_geometry", geom)
        self._settings.setValue("ui/3d_layout_mode", "zero_gap")
        self._settings.setValue("ui/3d_material_id", self.material_combo.currentData())
        self._settings.setValue("ui/3d_camera_mode", self.camera_combo.currentText())
        self._settings.setValue("ui/3d_zoom_slider", self.zoom_slider.value())
        self._settings.setValue("ui/3d_global_thickness_mm", self.thickness_spin.value())
        self._settings.setValue("ui/3d_material_offset_mm", self.offset_spin.value())
        self._settings.setValue("ui/3d_back_lip_gap_mm", self.back_lip_gap_spin.value())
        self._settings.setValue("ui/3d_color_override_enabled", self.color_btn.isChecked())
        self._settings.setValue("ui/3d_hud_expanded", self.hud.is_expanded())
        if self._color_override.isValid():
            self._settings.setValue("ui/3d_color_override_name", self._color_override.name())
        super().closeEvent(event)

    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:
        super().resizeEvent(event)
        self._apply_responsive_layout()

    def set_loading_state(self, loading: bool, message: str = "") -> None:
        self.loading_label.setVisible(bool(loading))
        self.loading_label.setText(message or "Loading 3D scene...")

    def set_scene_packet(self, packet: ScenePacket) -> None:
        self._scene_zero = packet
        self.canvas.set_scene_packet(self._scene_zero)
        # Always start from facade-front to reflect installation continuity.
        self.camera_combo.blockSignals(True)
        self.camera_combo.setCurrentText("Facade Front")
        self.camera_combo.blockSignals(False)
        self.canvas.set_camera_mode("Facade Front")
        self.canvas.reset_camera()
        self.canvas.set_layout_mode("zero_gap")
        self._apply_material_and_color()
        self.canvas.set_global_thickness_mm(self.thickness_spin.value())
        self.canvas.set_material_offset_mm(self.offset_spin.value())
        self.canvas.set_back_lip_gap_mm(self.back_lip_gap_spin.value())
        self.set_loading_state(False)

    def set_scene_data(self, scene_data: dict[str, Any]) -> None:
        zero_packet = _scene_packet_from_dict(scene_data.get("scene_data"))
        self.set_scene_packet(zero_packet)

    def _target_screen_available_geometry(self) -> QtCore.QRect:
        screen = None
        parent_widget = self.parentWidget()
        if parent_widget is not None and parent_widget.windowHandle() is not None:
            screen = parent_widget.windowHandle().screen()
        if screen is None:
            screen = QtGui.QGuiApplication.screenAt(QtGui.QCursor.pos())
        if screen is None:
            screen = QtGui.QGuiApplication.primaryScreen()
        if screen is None:
            return QtCore.QRect(0, 0, 1280, 800)
        return screen.availableGeometry()

    def _clamp_geometry_to_screen(self, available: QtCore.QRect) -> None:
        width = min(self.width(), available.width())
        height = min(self.height(), available.height())
        self.resize(width, height)

        max_x = available.x() + max(0, available.width() - self.width())
        max_y = available.y() + max(0, available.height() - self.height())
        new_x = min(max(self.x(), available.x()), max_x)
        new_y = min(max(self.y(), available.y()), max_y)
        self.move(new_x, new_y)

    def _apply_initial_geometry(self) -> None:
        available = self._target_screen_available_geometry()
        raw = self._settings.value("ui/3d_dialog_geometry_v2", None)
        if raw is None:
            raw = self._settings.value("ui/3d_dialog_geometry", None)
        restored = False
        if isinstance(raw, QtCore.QByteArray) and not raw.isEmpty():
            restored = bool(self.restoreGeometry(raw))
        elif isinstance(raw, (bytes, bytearray)) and len(raw) > 0:
            restored = bool(self.restoreGeometry(QtCore.QByteArray(bytes(raw))))

        if not restored:
            width = min(available.width(), max(900, int(available.width() * 0.92)))
            height = min(available.height(), max(560, int(available.height() * 0.92)))
            self.resize(width, height)
            self.move(
                available.x() + max(0, (available.width() - width) // 2),
                available.y() + max(0, (available.height() - height) // 2),
            )
            self._apply_responsive_layout()
            return

        self._clamp_geometry_to_screen(available)
        self._apply_responsive_layout()

    @staticmethod
    def _bool_setting(value: Any, default: bool = False) -> bool:
        if value is None:
            return default
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "on"}
        return bool(value)

    def _restore_ui_settings(self) -> None:
        material_id = str(self._settings.value("ui/3d_material_id", "aluminum"))
        idx_mat = self.material_combo.findData(material_id)
        self.material_combo.setCurrentIndex(idx_mat if idx_mat >= 0 else 0)

        camera_mode = str(self._settings.value("ui/3d_camera_mode", "Facade Front"))
        idx_camera = self.camera_combo.findText(camera_mode)
        self.camera_combo.setCurrentIndex(idx_camera if idx_camera >= 0 else 0)

        zoom_value = int(self._settings.value("ui/3d_zoom_slider", 100))
        self.zoom_slider.setValue(max(5, min(20000, zoom_value)))

        self.thickness_spin.setValue(float(self._settings.value("ui/3d_global_thickness_mm", 2.0)))
        self.offset_spin.setValue(float(self._settings.value("ui/3d_material_offset_mm", 0.0)))
        self.back_lip_gap_spin.setValue(float(self._settings.value("ui/3d_back_lip_gap_mm", 2.0)))

        color_name = str(self._settings.value("ui/3d_color_override_name", ""))
        if color_name:
            c = QtGui.QColor(color_name)
            if c.isValid():
                self._color_override = c
        color_enabled = self._bool_setting(self._settings.value("ui/3d_color_override_enabled", False), False)
        self.color_btn.setChecked(color_enabled)
        hud_expanded = self._bool_setting(self._settings.value("ui/3d_hud_expanded", False), False)
        self.hud.set_expanded(hud_expanded)
        self._sync_color_button()
        self._apply_material_and_color()
        self.canvas.set_zoom_factor(self.zoom_slider.value() / 100.0)
        self.canvas.set_camera_mode(self.camera_combo.currentText())
        self.canvas.set_layout_mode("zero_gap")
        self.canvas.set_back_lip_gap_mm(self.back_lip_gap_spin.value())

    def _sync_color_button(self) -> None:
        if self.color_btn.isChecked() and self._color_override.isValid():
            self.color_btn.setText(self._color_override.name().upper())
            self.color_btn.setStyleSheet(
                f"QPushButton {{ background: {self._color_override.name()}; color: #000; }}"
            )
        else:
            self.color_btn.setText("Custom")
            self.color_btn.setStyleSheet("")

    def _apply_material_and_color(self) -> None:
        material_id = str(self.material_combo.currentData() or "aluminum")
        self.canvas.set_material_preset(material_id)
        self.canvas.set_color_override(
            self._color_override if self._color_override.isValid() else None,
            self.color_btn.isChecked(),
        )
        self.canvas.set_global_thickness_mm(self.thickness_spin.value())
        self.canvas.set_material_offset_mm(self.offset_spin.value())

    def _on_material_changed(self, _index: int) -> None:
        mat_id = str(self.material_combo.currentData() or "")
        for preset in self._material_presets:
            if preset.material_id == mat_id:
                self.offset_spin.blockSignals(True)
                self.offset_spin.setValue(float(preset.default_thickness_offset_mm))
                self.offset_spin.blockSignals(False)
                break
        self._apply_material_and_color()

    def _on_color_clicked(self, checked: bool) -> None:
        if checked:
            start_color = self._color_override if self._color_override.isValid() else QtGui.QColor("#c5ccd5")
            picked = QtWidgets.QColorDialog.getColor(start_color, self, "Select panel tint")
            if not picked.isValid():
                self.color_btn.blockSignals(True)
                self.color_btn.setChecked(False)
                self.color_btn.blockSignals(False)
                checked = False
            else:
                self._color_override = picked
        self._sync_color_button()
        self._apply_material_and_color()

    def _on_canvas_zoom_changed(self, zoom_value: float) -> None:
        slider_value = int(max(5, min(20000, round(zoom_value * 100.0))))
        if slider_value == self.zoom_slider.value():
            return
        self.zoom_slider.blockSignals(True)
        self.zoom_slider.setValue(slider_value)
        self.zoom_slider.blockSignals(False)

    def _on_renderer_ready(self) -> None:
        self.set_loading_state(False)

    def _on_renderer_failed(self, message: str) -> None:
        self.loading_label.setText(f"Renderer fallback active: {message}")
        self.loading_label.setVisible(True)
        self._fallback_msg_timer.start(4500)

    def _on_hud_expanded_changed(self, expanded: bool) -> None:
        _ = expanded
        self._apply_responsive_layout()

    def _capture(self) -> None:
        out_dir = Path.cwd() / "output_halftone" / "renders"
        out_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out = out_dir / f"installation_view_{ts}.png"
        if self.canvas.capture_png(str(out)):
            self.loading_label.setText(f"Capture saved: {out.name}")
            self.loading_label.setVisible(True)
        else:
            self.loading_label.setText("Capture failed.")
            self.loading_label.setVisible(True)

    def _sync_more_menu(self) -> None:
        self.more_action_color.blockSignals(True)
        self.more_action_color.setChecked(self.color_btn.isChecked())
        self.more_action_color.blockSignals(False)
        self.more_action_color.setText(
            "Custom Color: ON" if self.color_btn.isChecked() else "Custom Color: OFF"
        )
        self.more_action_thickness.setText(
            f"Set Thickness... ({self.thickness_spin.value():.2f} mm)"
        )
        self.more_action_offset.setText(
            f"Set Offset... ({self.offset_spin.value():.2f} mm)"
        )
        self.more_action_back_lip_gap.setText(
            f"Set Back Lip Gap... ({self.back_lip_gap_spin.value():.2f} mm)"
        )

    def _toggle_color_from_more(self, checked: bool) -> None:
        self.color_btn.blockSignals(True)
        self.color_btn.setChecked(bool(checked))
        self.color_btn.blockSignals(False)
        self._on_color_clicked(bool(checked))
        self._sync_more_menu()

    def _set_thickness_from_more(self) -> None:
        value, ok = QtWidgets.QInputDialog.getDouble(
            self,
            "Set Thickness",
            "Thickness (mm):",
            float(self.thickness_spin.value()),
            0.1,
            20.0,
            2,
        )
        if ok:
            self.thickness_spin.setValue(float(value))

    def _set_offset_from_more(self) -> None:
        value, ok = QtWidgets.QInputDialog.getDouble(
            self,
            "Set Material Offset",
            "Offset (mm):",
            float(self.offset_spin.value()),
            -5.0,
            5.0,
            2,
        )
        if ok:
            self.offset_spin.setValue(float(value))

    def _set_back_lip_gap_from_more(self) -> None:
        value, ok = QtWidgets.QInputDialog.getDouble(
            self,
            "Set Back Lip Gap",
            "Back Lip Gap (mm):",
            float(self.back_lip_gap_spin.value()),
            0.0,
            10.0,
            2,
        )
        if ok:
            self.back_lip_gap_spin.setValue(float(value))

    def _apply_responsive_layout(self) -> None:
        width = max(1, self.width())
        is_wide = width >= RESP_WIDE
        is_medium = RESP_MEDIUM <= width < RESP_WIDE
        is_narrow = width < RESP_MEDIUM

        show_secondary = is_wide
        for widget in (
            self.color_btn,
            self.lbl_thickness,
            self.thickness_spin,
            self.lbl_offset,
            self.offset_spin,
            self.lbl_back_lip_gap,
            self.back_lip_gap_spin,
            self.capture_btn,
        ):
            widget.setVisible(show_secondary)

        self.more_btn.setVisible(not is_wide)
        self.lbl_material.setText("Material" if is_wide else "Mat")
        self.lbl_thickness.setText("Thickness" if is_wide else "Thk")
        self.lbl_offset.setText("Offset" if is_wide else "Off")
        self.lbl_back_lip_gap.setText("Back Gap" if is_wide else "Gap")
        self.reset_cam_btn.setText("Reset Cam" if is_wide else "Reset")
        self.capture_btn.setText("Capture" if is_wide else "Snap")
        self.view_label.setText("Installation" if not is_narrow else "Install")

        if is_wide:
            self.camera_combo.setMaximumWidth(220)
            self.material_combo.setMaximumWidth(250)
            self.zoom_slider.setMinimumWidth(220)
        elif is_medium:
            self.camera_combo.setMaximumWidth(180)
            self.material_combo.setMaximumWidth(200)
            self.zoom_slider.setMinimumWidth(160)
        else:
            self.camera_combo.setMaximumWidth(160)
            self.material_combo.setMaximumWidth(170)
            self.zoom_slider.setMinimumWidth(110)
        self.setMinimumSize(640, 420)
