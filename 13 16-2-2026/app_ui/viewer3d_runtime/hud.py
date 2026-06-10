from __future__ import annotations

from PySide6 import QtCore, QtGui, QtWidgets

from app_ui.viewer3d_runtime.contracts import RenderStats


class InstallationHud(QtWidgets.QWidget):
    expandedChanged = QtCore.Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stats = RenderStats()
        self._expanded = False
        self._summary_text = "Installation View"

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(3)

        header = QtWidgets.QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)

        self.summary_label = QtWidgets.QLabel("Installation View")
        self.summary_label.setObjectName("statusMono")
        self.summary_label.setMinimumWidth(0)
        self.summary_label.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Ignored,
            QtWidgets.QSizePolicy.Policy.Preferred,
        )
        header.addWidget(self.summary_label, 1)

        self.details_btn = QtWidgets.QToolButton()
        self.details_btn.setText("Details")
        self.details_btn.setCheckable(True)
        self.details_btn.setAutoRaise(False)
        self.details_btn.setToolTip("Show extended 3D runtime details")
        self.details_btn.toggled.connect(self.set_expanded)
        header.addWidget(self.details_btn, 0)
        root.addLayout(header)

        self.details_label = QtWidgets.QLabel("")
        self.details_label.setObjectName("statusMono")
        self.details_label.setMinimumWidth(0)
        self.details_label.setWordWrap(True)
        self.details_label.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Ignored,
            QtWidgets.QSizePolicy.Policy.Preferred,
        )
        self.details_label.setVisible(False)
        root.addWidget(self.details_label)

    def is_expanded(self) -> bool:
        return bool(self._expanded)

    @QtCore.Slot(bool)
    def set_expanded(self, expanded: bool) -> None:
        expanded = bool(expanded)
        if expanded == self._expanded:
            return
        self._expanded = expanded
        self.details_btn.blockSignals(True)
        self.details_btn.setChecked(expanded)
        self.details_btn.blockSignals(False)
        self.details_label.setVisible(expanded)
        self._refresh_labels()
        self.expandedChanged.emit(expanded)

    def _summary_line(self, stats: RenderStats) -> str:
        if stats.backend_effective == "native" and stats.hardware_accelerated:
            gpu_label = stats.gpu_renderer or stats.gpu_vendor or "Hardware GPU"
            backend = f"GPU: {gpu_label}"
        elif stats.backend_effective == "cpu":
            backend = "CPU Fallback"
        else:
            backend = stats.backend_effective or stats.backend
        aa_text = f"AA {stats.aa_samples}x" if stats.aa_samples > 0 else "AA ?"
        anchor_text = "Anchor OK" if stats.anchor_locked else "Anchor --"
        return (
            f"{backend} | Panels {stats.total_panels} | "
            f"Holes {stats.loaded_holes}/{stats.total_holes} | "
            f"FPS {stats.fps:.1f} | {stats.frame_time_ms:.2f} ms | {aa_text} | {anchor_text}"
        )

    def _details_line(self, stats: RenderStats) -> str:
        res_text = f"{max(0, stats.render_w_px)}x{max(0, stats.render_h_px)} @ {stats.dpr:.2f} DPR"
        fallback = stats.fallback_message.strip()
        fallback_part = f" | Fallback: {fallback}" if fallback else ""
        gpu_part = ""
        if stats.gpu_vendor or stats.gpu_renderer or stats.gpu_version:
            gpu_label = " / ".join(part for part in (stats.gpu_vendor, stats.gpu_renderer) if part).strip()
            if not gpu_label:
                gpu_label = "Unknown GPU"
            accel = "HW" if stats.hardware_accelerated else "SW"
            version = f" | GL: {stats.gpu_version}" if stats.gpu_version else ""
            gpu_part = f" | GPU: {gpu_label} ({accel}){version}"
        return (
            f"Renderer: {stats.renderer_version} | First frame: {stats.first_frame_ms:.1f} ms | "
            f"View: {stats.view_mode} | Camera: {stats.camera_mode} | "
            f"Layout: {stats.layout_mode} | Material: {stats.material_name} | "
            f"Anchor: ({stats.anchor_cx:.3f}, {stats.anchor_cy:.3f}, {stats.anchor_cz:.3f}) | "
            f"Pan: ({stats.camera_pan_world_x:.3f}, {stats.camera_pan_world_y:.3f}) | "
            f"Res: {res_text}{gpu_part}{fallback_part}"
        )

    def _refresh_labels(self) -> None:
        self._summary_text = self._summary_line(self._stats)
        self._update_elided_summary()
        self.details_label.setText(self._details_line(self._stats))
        self.details_label.setVisible(self._expanded)

    def apply_stats(self, stats: RenderStats) -> None:
        self._stats = stats
        self._refresh_labels()

    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:
        super().resizeEvent(event)
        self._update_elided_summary()

    def _update_elided_summary(self) -> None:
        metrics = self.summary_label.fontMetrics()
        available = max(16, self.summary_label.width() - 8)
        elided = metrics.elidedText(
            self._summary_text,
            QtCore.Qt.TextElideMode.ElideRight,
            available,
        )
        self.summary_label.setText(elided)
