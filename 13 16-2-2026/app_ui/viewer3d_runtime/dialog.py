from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6 import QtCore, QtGui, QtWidgets

from app_ui.viewer3d_runtime.canvas import InstallationCanvas
from app_ui.viewer3d_runtime.contracts import InstallationScenePacketV1
from app_ui.viewer3d_runtime.hud import InstallationHud
from app_ui.viewer3d_runtime.material_library import get_material_presets


def _scene_packet_from_dict(data: dict[str, Any] | None) -> InstallationScenePacketV1:
    if not isinstance(data, dict):
        return InstallationScenePacketV1()
    packet = InstallationScenePacketV1(
        panels_front_face=list(data.get("panels_front_face", [])),
        panels_returns=list(data.get("panels_returns", [])),
        panel_meta=list(data.get("panel_meta", [])),
        perforation_instances=list(data.get("perforation_instances", [])),
        mark_instances=list(data.get("mark_instances", [])),
        scene_bounds=tuple(data.get("scene_bounds", (0.0, 0.0, 0.0, 0.0, 0.0, 0.0))),
        scene_anchor=tuple(data.get("scene_anchor", (0.0, 0.0, 0.0))),
        scene_extents=tuple(data.get("scene_extents", (1.0, 1.0, 0.01))),
        flange_depths=list(data.get("flange_depths", [])),
        panel_count=int(data.get("panel_count", data.get("total_panels", 0))),
        hole_count=int(data.get("hole_count", data.get("total_holes", 0))),
        panel_boxes=list(data.get("panel_boxes", [])),
        hole_instances=list(data.get("hole_instances", [])),
        panel_mat_ids=list(data.get("panel_mat_ids", [])),
        panel_layout_rc=list(data.get("panel_layout_rc", [])),
        panel_fold_meta=list(data.get("panel_fold_meta", [])),
        total_panels=int(data.get("total_panels", 0)),
        total_holes=int(data.get("total_holes", 0)),
        thickness_m=float(data.get("thickness_m", 0.002)),
        project_spacing_m=float(data.get("project_spacing_m", 0.0)),
        layout_mode=str(data.get("layout_mode", "installation_auto")),
        panel_cols=int(data.get("panel_cols", 0)),
        panel_rows=int(data.get("panel_rows", 0)),
    )
    return packet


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
        self._material_presets = get_material_presets()
        self._color_override = QtGui.QColor()
        self._scene_packet = InstallationScenePacketV1()

        self._build_ui()
        self._connect_signals()
        self._restore_ui_settings()
        self._apply_initial_geometry()

    def _build_ui(self) -> None:
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        bar = QtWidgets.QHBoxLayout()
        bar.setSpacing(8)

        bar.addWidget(QtWidgets.QLabel("Camera", self))
        self.camera_combo = QtWidgets.QComboBox(self)
        self.camera_combo.addItems(["Facade Front", "Orbit 360"])
        self.camera_combo.setToolTip("Orbit 360: Shift + Left Drag = Roll")
        bar.addWidget(self.camera_combo)

        bar.addWidget(QtWidgets.QLabel("Zoom", self))
        self.zoom_slider = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal, self)
        self.zoom_slider.setRange(5, 20000)
        self.zoom_slider.setValue(100)
        self.zoom_slider.setMinimumWidth(180)
        bar.addWidget(self.zoom_slider, 1)

        bar.addWidget(QtWidgets.QLabel("Material", self))
        self.material_combo = QtWidgets.QComboBox(self)
        for preset in self._material_presets:
            self.material_combo.addItem(preset.display_name, preset.material_id)
        bar.addWidget(self.material_combo)

        self.color_btn = QtWidgets.QPushButton("Color", self)
        self.color_btn.setCheckable(True)
        bar.addWidget(self.color_btn)

        bar.addWidget(QtWidgets.QLabel("Thickness", self))
        self.thickness_spin = QtWidgets.QDoubleSpinBox(self)
        self.thickness_spin.setRange(0.1, 20.0)
        self.thickness_spin.setSingleStep(0.1)
        self.thickness_spin.setDecimals(2)
        self.thickness_spin.setSuffix(" mm")
        self.thickness_spin.setValue(2.0)
        bar.addWidget(self.thickness_spin)

        self.reset_cam_btn = QtWidgets.QPushButton("Reset", self)
        bar.addWidget(self.reset_cam_btn)
        self.capture_btn = QtWidgets.QPushButton("Capture", self)
        bar.addWidget(self.capture_btn)

        root.addLayout(bar)

        self.hud = InstallationHud(self)
        root.addWidget(self.hud, 0)

        self.loading_label = QtWidgets.QLabel("Loading 3D scene...", self)
        self.loading_label.setObjectName("warningLabel")
        self.loading_label.setVisible(False)
        root.addWidget(self.loading_label, 0)

        self.canvas = InstallationCanvas(self)
        self.canvas.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Expanding,
        )
        root.addWidget(self.canvas, 1)

    def _connect_signals(self) -> None:
        self.camera_combo.currentTextChanged.connect(self.canvas.set_camera_mode)
        self.zoom_slider.valueChanged.connect(lambda v: self.canvas.set_zoom_factor(v / 100.0))
        self.canvas.zoomChanged.connect(self._on_canvas_zoom_changed)
        self.material_combo.currentIndexChanged.connect(self._on_material_changed)
        self.color_btn.clicked.connect(self._on_color_clicked)
        self.thickness_spin.valueChanged.connect(self.canvas.set_global_thickness_mm)
        self.reset_cam_btn.clicked.connect(self.canvas.reset_camera)
        self.capture_btn.clicked.connect(self._capture)
        self.canvas.statsChanged.connect(self.hud.apply_stats)
        self.canvas.rendererReady.connect(self._on_renderer_ready)
        self.canvas.rendererFailed.connect(self._on_renderer_failed)

    def set_loading_state(self, loading: bool, message: str = "") -> None:
        self.loading_label.setVisible(bool(loading))
        self.loading_label.setText(message or "Loading 3D scene...")

    def set_scene_packet(self, packet: InstallationScenePacketV1) -> None:
        self._scene_packet = packet
        self.canvas.set_scene_packet(packet)
        self.camera_combo.blockSignals(True)
        self.camera_combo.setCurrentText("Facade Front")
        self.camera_combo.blockSignals(False)
        self.canvas.set_camera_mode("Facade Front")
        self.canvas.reset_camera()
        self.canvas.set_layout_mode("zero_gap")
        self.canvas.set_material_offset_mm(0.0)
        self.canvas.set_back_lip_gap_mm(2.0)
        self._apply_material_and_color()
        self.canvas.set_global_thickness_mm(self.thickness_spin.value())
        self.set_loading_state(False)

    def set_scene_data(self, scene_data: dict[str, Any]) -> None:
        packet = _scene_packet_from_dict(scene_data.get("scene_data"))
        self.set_scene_packet(packet)

    def _apply_material_and_color(self) -> None:
        material_id = str(self.material_combo.currentData() or "aluminum")
        self.canvas.set_material_preset(material_id)
        self.canvas.set_color_override(
            self._color_override if self._color_override.isValid() else None,
            self.color_btn.isChecked(),
        )

    def _on_material_changed(self, _index: int) -> None:
        self._apply_material_and_color()

    def _on_color_clicked(self, checked: bool) -> None:
        if checked:
            start_color = self._color_override if self._color_override.isValid() else QtGui.QColor("#c8ced6")
            picked = QtWidgets.QColorDialog.getColor(start_color, self, "Panel color")
            if not picked.isValid():
                self.color_btn.blockSignals(True)
                self.color_btn.setChecked(False)
                self.color_btn.blockSignals(False)
            else:
                self._color_override = picked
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
        self.set_loading_state(True, f"Renderer fallback: {message}")

    def _capture(self) -> None:
        out_dir = Path.cwd() / "output_halftone" / "renders"
        out_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out = out_dir / f"installation_view_{ts}.png"
        if self.canvas.capture_png(str(out)):
            self.set_loading_state(True, f"Capture saved: {out.name}")
        else:
            self.set_loading_state(True, "Capture failed.")

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:
        self._settings.setValue("ui/3d_dialog_geometry_v2", self.saveGeometry())
        self._settings.setValue("ui/3d_material_id", self.material_combo.currentData())
        self._settings.setValue("ui/3d_camera_mode", self.camera_combo.currentText())
        self._settings.setValue("ui/3d_zoom_slider", self.zoom_slider.value())
        self._settings.setValue("ui/3d_global_thickness_mm", self.thickness_spin.value())
        self._settings.setValue("ui/3d_color_override_enabled", self.color_btn.isChecked())
        if self._color_override.isValid():
            self._settings.setValue("ui/3d_color_override_name", self._color_override.name())
        super().closeEvent(event)

    def _restore_ui_settings(self) -> None:
        material_id = str(self._settings.value("ui/3d_material_id", "aluminum"))
        idx_material = self.material_combo.findData(material_id)
        self.material_combo.setCurrentIndex(idx_material if idx_material >= 0 else 0)

        camera_mode = str(self._settings.value("ui/3d_camera_mode", "Facade Front"))
        idx_camera = self.camera_combo.findText(camera_mode)
        self.camera_combo.setCurrentIndex(idx_camera if idx_camera >= 0 else 0)

        zoom_value = int(self._settings.value("ui/3d_zoom_slider", 100))
        self.zoom_slider.setValue(max(5, min(20000, zoom_value)))
        self.thickness_spin.setValue(float(self._settings.value("ui/3d_global_thickness_mm", 2.0)))

        color_name = str(self._settings.value("ui/3d_color_override_name", ""))
        if color_name:
            c = QtGui.QColor(color_name)
            if c.isValid():
                self._color_override = c
        color_enabled = str(self._settings.value("ui/3d_color_override_enabled", "false")).lower() in {
            "1",
            "true",
            "yes",
            "on",
        }
        self.color_btn.setChecked(color_enabled)
        self._apply_material_and_color()
        self.canvas.set_zoom_factor(self.zoom_slider.value() / 100.0)
        self.canvas.set_camera_mode(self.camera_combo.currentText())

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

    def _apply_initial_geometry(self) -> None:
        available = self._target_screen_available_geometry()
        raw = self._settings.value("ui/3d_dialog_geometry_v2", None)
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
            return

        width = min(self.width(), available.width())
        height = min(self.height(), available.height())
        self.resize(width, height)
        max_x = available.x() + max(0, available.width() - self.width())
        max_y = available.y() + max(0, available.height() - self.height())
        self.move(
            min(max(self.x(), available.x()), max_x),
            min(max(self.y(), available.y()), max_y),
        )
