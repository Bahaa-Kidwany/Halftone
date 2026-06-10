from __future__ import annotations

import math
import time
from dataclasses import dataclass

from PySide6 import QtCore, QtGui, QtWidgets

try:
    from PySide6.QtOpenGLWidgets import QOpenGLWidget
except Exception:  # pragma: no cover
    QOpenGLWidget = QtWidgets.QWidget  # type: ignore[misc,assignment]

from .contracts import RenderStats, ScenePacket
from .material_library import get_material_presets
from .native_bridge import NativeViewerBridge
from .scene_adapter import build_panel_boxes_from_fold_meta


@dataclass(slots=True)
class _DrawBox:
    poly: list[QtCore.QPointF]
    depth: float
    is_flange: bool


class InstallationCanvas(QOpenGLWidget):
    statsChanged = QtCore.Signal(object)
    rendererReady = QtCore.Signal()
    rendererFailed = QtCore.Signal(str)
    zoomChanged = QtCore.Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._configure_surface_format()
        self.setMinimumSize(640, 420)
        self.setMouseTracking(True)
        self._packet = ScenePacket()
        self._stats = RenderStats()

        self._bridge = NativeViewerBridge()
        self._native_active = bool(self._bridge.available)
        self._backend_name = "Native Auto GPU" if self._native_active else "CPU Fallback"
        self._stats.backend = self._backend_name
        self._stats.backend_effective = "native" if self._native_active else "cpu"
        self._stats.renderer_version = "installation_v3"
        self._stats.hardware_accelerated = bool(self._bridge.init_status.hardware_accelerated)
        self._stats.software_renderer_detected = bool(self._bridge.init_status.software_renderer_detected)
        self._stats.gpu_vendor = str(self._bridge.init_status.gpu_vendor)
        self._stats.gpu_renderer = str(self._bridge.init_status.gpu_renderer)
        self._stats.gpu_version = str(self._bridge.init_status.gpu_version)
        self._stats.camera_mode = "facade_front"
        self._stats.view_mode = "facade_front"
        self._stats.layout_mode = "installation_auto"

        self._camera_mode = "facade_front"
        self._layout_mode = "installation_auto"
        self._yaw_deg = 0.0
        self._pitch_deg = 0.0
        self._roll_deg = 0.0
        self._orbit_q = (0.0, 0.0, 0.0, 1.0)
        self._distance = 1.0
        self._zoom = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        self._last_mouse = QtCore.QPoint()
        self._mouse_left = False
        self._mouse_right = False
        self._arcball_active = False
        self._arcball_anchor = (0.0, 0.0, 1.0)
        self._arcball_q_start = (0.0, 0.0, 0.0, 1.0)

        self._material_id = "aluminum"
        self._material_name = "Aluminum"
        self._material_offset_mm = 0.0
        self._global_thickness_mm = 2.0
        self._back_lip_gap_mm = 2.0
        self._color_override_enabled = False
        self._color_override_rgb = (0.0, 0.0, 0.0)

        self._first_frame_t0 = 0.0
        self._loaded_holes = 0
        self._target_holes = 0
        self._chunk_upload = 40_000
        self._ready_emitted = False
        self._last_frame_ms = 0.0
        self._last_fps = 0.0
        self._fallback_message = ""
        if not self._native_active and self._bridge.last_error:
            self._fallback_message = self._format_native_failure_message(
                self._bridge.last_error_reason,
                self._bridge.last_error,
            )
        self._stats.fallback_message = self._fallback_message
        self._stats.error_reason = str(self._bridge.last_error_reason)
        self._native_retry_count = 0
        self._native_max_retries = 1
        self._last_interaction_t = time.perf_counter()
        self._idle_threshold_s = 0.18
        self._idle_supersample_scale = 1.6
        self._idle_supersample_max_pixels = 7_500_000

        presets = get_material_presets()
        self._material_map = {p.material_id: p for p in presets}
        self._material_name_map = {p.display_name: p for p in presets}

        self._upload_timer = QtCore.QTimer(self)
        self._upload_timer.setInterval(16)
        self._upload_timer.timeout.connect(self._upload_tick)

        self._render_tick = QtCore.QTimer(self)
        self._render_tick.setInterval(16)
        self._render_tick.timeout.connect(self._render_tick_step)
        self._render_tick.start()

    def _configure_surface_format(self) -> None:
        if not hasattr(self, "setFormat"):
            return
        fmt = QtGui.QSurfaceFormat()
        fmt.setRenderableType(QtGui.QSurfaceFormat.RenderableType.OpenGL)
        fmt.setVersion(3, 3)
        fmt.setProfile(QtGui.QSurfaceFormat.OpenGLContextProfile.CompatibilityProfile)
        fmt.setDepthBufferSize(24)
        fmt.setStencilBufferSize(8)
        fmt.setSwapBehavior(QtGui.QSurfaceFormat.SwapBehavior.DoubleBuffer)
        fmt.setSwapInterval(1)
        fmt.setSamples(8)
        try:
            self.setFormat(fmt)
        except Exception:
            pass

    @staticmethod
    def _quat_normalize(q: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
        x, y, z, w = q
        n = math.sqrt((x * x) + (y * y) + (z * z) + (w * w))
        if n <= 1e-12:
            return 0.0, 0.0, 0.0, 1.0
        inv = 1.0 / n
        return x * inv, y * inv, z * inv, w * inv

    @staticmethod
    def _quat_conjugate(q: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
        x, y, z, w = q
        return -x, -y, -z, w

    @staticmethod
    def _quat_mul(
        a: tuple[float, float, float, float],
        b: tuple[float, float, float, float],
    ) -> tuple[float, float, float, float]:
        ax, ay, az, aw = a
        bx, by, bz, bw = b
        return (
            (aw * bx) + (ax * bw) + (ay * bz) - (az * by),
            (aw * by) - (ax * bz) + (ay * bw) + (az * bx),
            (aw * bz) + (ax * by) - (ay * bx) + (az * bw),
            (aw * bw) - (ax * bx) - (ay * by) - (az * bz),
        )

    @staticmethod
    def _quat_rotate(
        q: tuple[float, float, float, float],
        v: tuple[float, float, float],
    ) -> tuple[float, float, float]:
        qn = InstallationCanvas._quat_normalize(q)
        vx, vy, vz = v
        qv = (vx, vy, vz, 0.0)
        out = InstallationCanvas._quat_mul(
            InstallationCanvas._quat_mul(qn, qv),
            InstallationCanvas._quat_conjugate(qn),
        )
        return float(out[0]), float(out[1]), float(out[2])

    @staticmethod
    def _quat_from_axis_angle(
        axis: tuple[float, float, float],
        angle_rad: float,
    ) -> tuple[float, float, float, float]:
        ax, ay, az = axis
        norm = math.sqrt((ax * ax) + (ay * ay) + (az * az))
        if norm <= 1e-12:
            return 0.0, 0.0, 0.0, 1.0
        s = math.sin(angle_rad * 0.5) / norm
        c = math.cos(angle_rad * 0.5)
        return InstallationCanvas._quat_normalize((ax * s, ay * s, az * s, c))

    @staticmethod
    def _vec_dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
        return (a[0] * b[0]) + (a[1] * b[1]) + (a[2] * b[2])

    @staticmethod
    def _vec_cross(
        a: tuple[float, float, float],
        b: tuple[float, float, float],
    ) -> tuple[float, float, float]:
        return (
            (a[1] * b[2]) - (a[2] * b[1]),
            (a[2] * b[0]) - (a[0] * b[2]),
            (a[0] * b[1]) - (a[1] * b[0]),
        )

    @staticmethod
    def _vec_norm(v: tuple[float, float, float]) -> tuple[float, float, float]:
        n = math.sqrt((v[0] * v[0]) + (v[1] * v[1]) + (v[2] * v[2]))
        if n <= 1e-12:
            return 0.0, 0.0, 1.0
        inv = 1.0 / n
        return v[0] * inv, v[1] * inv, v[2] * inv

    @staticmethod
    def _quat_from_vectors(
        v0: tuple[float, float, float],
        v1: tuple[float, float, float],
    ) -> tuple[float, float, float, float]:
        a = InstallationCanvas._vec_norm(v0)
        b = InstallationCanvas._vec_norm(v1)
        d = InstallationCanvas._vec_dot(a, b)
        if d < -0.999999:
            axis = InstallationCanvas._vec_cross((1.0, 0.0, 0.0), a)
            if InstallationCanvas._vec_dot(axis, axis) < 1e-8:
                axis = InstallationCanvas._vec_cross((0.0, 1.0, 0.0), a)
            return InstallationCanvas._quat_from_axis_angle(axis, math.pi)
        c = InstallationCanvas._vec_cross(a, b)
        q = (c[0], c[1], c[2], 1.0 + d)
        return InstallationCanvas._quat_normalize(q)

    def _arcball_vector(self, pos: QtCore.QPoint) -> tuple[float, float, float]:
        w = max(2.0, float(self.width()))
        h = max(2.0, float(self.height()))
        x = ((2.0 * float(pos.x())) - w) / w
        y = (h - (2.0 * float(pos.y()))) / h
        ll = (x * x) + (y * y)
        if ll <= 1.0:
            z = math.sqrt(1.0 - ll)
            return x, y, z
        inv = 1.0 / math.sqrt(ll)
        return x * inv, y * inv, 0.0

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:
        self._upload_timer.stop()
        self._render_tick.stop()
        self._bridge.close()
        super().closeEvent(event)

    def initializeGL(self) -> None:  # noqa: N802
        # Native renderer uses the current OpenGL context during render calls.
        pass

    def resizeGL(self, w: int, h: int) -> None:  # noqa: N802
        _ = (w, h)

    def paintEvent(self, event: QtGui.QPaintEvent) -> None:
        if hasattr(super(), "paintEvent") and isinstance(self, QtWidgets.QWidget):
            # If we are a real QOpenGLWidget, Qt will route to paintGL.
            if type(self).__mro__[1].__name__ == "QOpenGLWidget":
                return super().paintEvent(event)
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
        self._paint_cpu_fallback(painter)
        painter.end()

    def paintGL(self) -> None:  # noqa: N802
        if self._native_active:
            dpr = max(1.0, float(self.devicePixelRatioF()))
            idle = (
                not self._mouse_left
                and not self._mouse_right
                and (time.perf_counter() - self._last_interaction_t) >= self._idle_threshold_s
            )
            supersample_scale = (
                self._compute_idle_supersample_scale(
                    self._idle_supersample_scale,
                    self.width(),
                    self.height(),
                    dpr,
                    self._idle_supersample_max_pixels,
                )
                if idle
                else 1.0
            )
            render_w = max(1, int(round(float(self.width()) * dpr * supersample_scale)))
            render_h = max(1, int(round(float(self.height()) * dpr * supersample_scale)))
            render_w = min(8192, render_w)
            render_h = min(8192, render_h)
            mode_flags = 1 if idle else 0
            stats = self._bridge.render_frame(render_w, render_h, mode_flags)
            self._apply_runtime_stats(stats)
            if not stats.get("ok"):
                error_msg = str(stats.get("error", "native render failed"))
                error_reason = str(stats.get("error_reason", "native_runtime_failed"))
                permanent_failure = error_reason in {
                    "software_gl_detected",
                    "driver_incompatible",
                    "module_missing",
                    "context_init_failed",
                }
                if not permanent_failure and self._try_recover_native_renderer(error_msg):
                    self.update()
                    return
                self._activate_cpu_fallback(error_reason, error_msg)
            else:
                self._stats.render_w_px = int(stats.get("render_w_px", render_w))
                self._stats.render_h_px = int(stats.get("render_h_px", render_h))
                self._stats.dpr = dpr
                self._stats.supersample_scale = supersample_scale
                self._stats.error_reason = ""
                self._stats.fallback_message = self._fallback_message
                if not self._ready_emitted and self._packet.total_panels > 0:
                    self._ready_emitted = True
                    if self._stats.first_frame_ms <= 0.0:
                        self._stats.first_frame_ms = float(
                            (time.perf_counter() - self._first_frame_t0) * 1000.0
                        )
                    self.rendererReady.emit()
                self.statsChanged.emit(self._stats)
                return

        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
        self._stats.backend_effective = "cpu"
        self._stats.render_w_px = int(round(float(self.width()) * max(1.0, float(self.devicePixelRatioF()))))
        self._stats.render_h_px = int(round(float(self.height()) * max(1.0, float(self.devicePixelRatioF()))))
        self._stats.dpr = max(1.0, float(self.devicePixelRatioF()))
        self._stats.aa_samples = 0
        self._stats.supersample_scale = 1.0
        self._stats.camera_pan_world_x = float(self._pan_x)
        self._stats.camera_pan_world_y = float(self._pan_y)
        self._stats.hardware_accelerated = False
        self._stats.fallback_message = self._fallback_message
        self.statsChanged.emit(self._stats)
        self._paint_cpu_fallback(painter)
        painter.end()

    def set_scene_packet(self, packet: ScenePacket) -> None:
        self._packet = packet
        self._rebuild_panel_geometry_from_meta(push_native=False)
        self._target_holes = int(packet.total_holes)
        self._loaded_holes = 0
        self._fallback_message = ""
        self._native_retry_count = 0
        self._ready_emitted = False
        self._first_frame_t0 = time.perf_counter()
        self._chunk_upload = 40_000

        self._stats.total_panels = int(packet.total_panels)
        self._stats.total_holes = int(packet.total_holes)
        self._stats.loaded_holes = 0
        self._stats.backend = self._backend_name
        self._stats.backend_effective = "native" if self._native_active else "cpu"
        self._stats.material_name = self._material_name
        self._stats.layout_mode = "installation_auto"
        self._stats.first_frame_ms = 0.0
        self._stats.error_reason = ""
        self._stats.anchor_cx = float(packet.scene_anchor[0]) if len(packet.scene_anchor) >= 3 else 0.0
        self._stats.anchor_cy = float(packet.scene_anchor[1]) if len(packet.scene_anchor) >= 3 else 0.0
        self._stats.anchor_cz = float(packet.scene_anchor[2]) if len(packet.scene_anchor) >= 3 else 0.0
        self._stats.anchor_locked = bool(packet.total_panels > 0)
        self._stats.camera_pan_world_x = float(self._pan_x)
        self._stats.camera_pan_world_y = float(self._pan_y)
        self._stats.fallback_message = self._fallback_message
        self.statsChanged.emit(self._stats)

        if self._native_active:
            try:
                self._bridge.set_scene(packet.as_dict())
                self._sync_native_runtime_state()
            except Exception as exc:
                self._activate_cpu_fallback("context_init_failed", str(exc))

        self._upload_timer.start()
        self.update()

    def set_layout_mode(self, mode: str) -> None:
        _ = mode
        self._layout_mode = "installation_auto"
        self._stats.layout_mode = "installation_auto"
        if self._native_active:
            self._bridge.set_layout_mode("zero_gap", 0.0)
        self._mark_interaction()
        self.statsChanged.emit(self._stats)
        self.update()

    def set_zoom_factor(self, zoom: float) -> None:
        self._zoom = max(0.05, min(200.0, float(zoom)))
        self._distance = max(0.05, 1.0 / max(0.05, self._zoom))
        if self._native_active:
            self._bridge.set_zoom(self._zoom)
        self._mark_interaction()
        self.zoomChanged.emit(self._zoom)
        self.update()

    def set_camera_mode(self, mode: str) -> None:
        t = str(mode).strip().lower()
        if t.startswith("facade"):
            self._camera_mode = "facade_front"
            self._yaw_deg = 0.0
            self._pitch_deg = 0.0
            self._roll_deg = 0.0
            self._orbit_q = (0.0, 0.0, 0.0, 1.0)
            self._pan_x = 0.0
            self._pan_y = 0.0
        else:
            self._camera_mode = "orbit"
            self._yaw_deg = 0.0
            self._pitch_deg = 0.0
            self._roll_deg = 0.0
        self._stats.camera_mode = self._camera_mode
        self._stats.view_mode = self._camera_mode
        if self._native_active:
            self._bridge.set_camera_mode(0 if self._camera_mode == "facade_front" else 1)
        self._mark_interaction()
        self.statsChanged.emit(self._stats)
        self.update()

    def set_material_name(self, name: str) -> None:
        preset = self._material_name_map.get(str(name))
        if preset is None:
            return
        self.set_material_preset(preset.material_id)

    def set_material_preset(self, material_id: str) -> None:
        preset = self._material_map.get(material_id)
        if preset is None:
            return
        self._material_id = preset.material_id
        self._material_name = preset.display_name
        self._material_offset_mm = float(preset.default_thickness_offset_mm)
        self._stats.material_name = self._material_name
        if self._native_active:
            self._bridge.set_material_preset(self._material_id)
            self._bridge.set_thickness_params(self._global_thickness_mm, self._material_offset_mm)
        self.statsChanged.emit(self._stats)
        self.update()

    def set_global_thickness_mm(self, value_mm: float) -> None:
        self._global_thickness_mm = max(0.1, float(value_mm))
        if self._native_active:
            self._bridge.set_thickness_params(self._global_thickness_mm, self._material_offset_mm)
        self.update()

    def set_material_offset_mm(self, value_mm: float) -> None:
        self._material_offset_mm = float(value_mm)
        if self._native_active:
            self._bridge.set_thickness_params(self._global_thickness_mm, self._material_offset_mm)
        self.update()

    def set_back_lip_gap_mm(self, value_mm: float) -> None:
        self._back_lip_gap_mm = max(0.0, min(10.0, float(value_mm)))
        self._rebuild_panel_geometry_from_meta(push_native=True)
        self._mark_interaction()
        self.update()

    @staticmethod
    def _flatten_rows(rows: list[tuple[float, ...]], row_len: int) -> list[float]:
        out: list[float] = []
        for row in rows:
            if len(row) != row_len:
                continue
            out.extend(float(v) for v in row)
        return out

    @staticmethod
    def _flatten_int_rows(rows: list[tuple[int, int]], row_len: int) -> list[int]:
        out: list[int] = []
        for row in rows:
            if len(row) != row_len:
                continue
            out.extend(int(v) for v in row)
        return out

    @staticmethod
    def _compute_idle_supersample_scale(
        base_scale: float,
        width: int,
        height: int,
        dpr: float,
        max_pixels: int,
    ) -> float:
        scale = max(1.0, float(base_scale))
        base_pixels = max(1.0, float(width)) * max(1.0, float(height)) * max(1.0, float(dpr)) ** 2
        pixel_budget = max(base_pixels, float(max_pixels))
        limited_scale = math.sqrt(pixel_budget / base_pixels)
        return max(1.0, min(scale, limited_scale))

    def _mark_interaction(self) -> None:
        self._last_interaction_t = time.perf_counter()

    @staticmethod
    def _format_native_failure_message(reason: str, detail: str) -> str:
        label_map = {
            "module_missing": "Native GPU module missing",
            "context_init_failed": "GPU context init failed",
            "driver_incompatible": "GPU driver incompatible",
            "software_gl_detected": "Software OpenGL rejected",
            "native_runtime_failed": "Native GPU render failed",
            "native_import_failed": "Native GPU import failed",
            "native_unavailable": "Native GPU unavailable",
        }
        label = label_map.get(str(reason or "").strip(), "Native GPU unavailable")
        detail = str(detail or "").strip()
        return f"{label}: {detail}" if detail else label

    def _apply_runtime_stats(self, stats: dict) -> None:
        self._last_fps = float(stats.get("fps", self._last_fps))
        self._last_frame_ms = float(stats.get("frame_time_ms", self._last_frame_ms))
        self._stats.fps = self._last_fps
        self._stats.frame_time_ms = self._last_frame_ms
        self._stats.first_frame_ms = float(stats.get("first_frame_ms", self._stats.first_frame_ms))
        self._stats.loaded_holes = int(stats.get("loaded_holes", self._loaded_holes))
        self._stats.layout_mode = "installation_auto"
        self._stats.material_name = self._material_name
        self._stats.camera_mode = self._camera_mode
        self._stats.view_mode = self._camera_mode
        self._stats.render_w_px = int(stats.get("render_w_px", self._stats.render_w_px))
        self._stats.render_h_px = int(stats.get("render_h_px", self._stats.render_h_px))
        self._stats.aa_samples = int(stats.get("aa_samples", self._stats.aa_samples))
        self._stats.backend_effective = str(stats.get("backend_effective", self._stats.backend_effective))
        self._stats.anchor_cx = float(stats.get("anchor_cx", self._stats.anchor_cx))
        self._stats.anchor_cy = float(stats.get("anchor_cy", self._stats.anchor_cy))
        self._stats.anchor_cz = float(stats.get("anchor_cz", self._stats.anchor_cz))
        self._stats.anchor_locked = bool(stats.get("anchor_locked", self._stats.anchor_locked))
        self._stats.camera_pan_world_x = float(stats.get("camera_pan_world_x", self._pan_x))
        self._stats.camera_pan_world_y = float(stats.get("camera_pan_world_y", self._pan_y))
        self._stats.error_reason = str(stats.get("error_reason", self._stats.error_reason))
        self._stats.gpu_vendor = str(stats.get("gpu_vendor", self._stats.gpu_vendor))
        self._stats.gpu_renderer = str(stats.get("gpu_renderer", self._stats.gpu_renderer))
        self._stats.gpu_version = str(stats.get("gpu_version", self._stats.gpu_version))
        self._stats.hardware_accelerated = bool(
            stats.get("hardware_accelerated", self._stats.hardware_accelerated)
        )
        self._stats.software_renderer_detected = bool(
            stats.get("software_renderer_detected", self._stats.software_renderer_detected)
        )

    def _activate_cpu_fallback(self, reason: str, detail: str, emit_signal: bool = True) -> None:
        self._native_active = False
        self._backend_name = "CPU Fallback"
        self._stats.backend = self._backend_name
        self._stats.backend_effective = "cpu"
        self._stats.error_reason = str(reason or "cpu_fallback")
        self._fallback_message = self._format_native_failure_message(reason, detail)
        self._stats.fallback_message = self._fallback_message
        if emit_signal:
            self.rendererFailed.emit(detail or self._fallback_message)

    def _sync_native_runtime_state(self) -> None:
        if not self._native_active:
            return
        if len(self._packet.scene_anchor) >= 3 and len(self._packet.scene_extents) >= 3:
            self._bridge.set_scene_anchor(
                float(self._packet.scene_anchor[0]),
                float(self._packet.scene_anchor[1]),
                float(self._packet.scene_anchor[2]),
                float(self._packet.scene_extents[0]),
                float(self._packet.scene_extents[1]),
                float(self._packet.scene_extents[2]),
            )
        self._bridge.set_camera_mode(0 if self._camera_mode == "facade_front" else 1)
        self._bridge.set_material_preset(self._material_id)
        self._bridge.set_color_override(
            self._color_override_rgb[0],
            self._color_override_rgb[1],
            self._color_override_rgb[2],
            self._color_override_enabled,
        )
        self._bridge.set_thickness_params(self._global_thickness_mm, self._material_offset_mm)
        self._bridge.set_layout_mode("zero_gap", 0.0)

    def _try_recover_native_renderer(self, error_msg: str) -> bool:
        if self._native_retry_count >= self._native_max_retries:
            return False
        self._native_retry_count += 1
        try:
            self._bridge.close()
        except Exception:
            pass
        self._bridge = NativeViewerBridge()
        if not self._bridge.available:
            self._activate_cpu_fallback(
                self._bridge.last_error_reason or "native_runtime_failed",
                self._bridge.last_error or error_msg,
                emit_signal=False,
            )
            return False
        self._native_active = True
        self._backend_name = "Native Auto GPU"
        self._stats.backend = self._backend_name
        self._stats.backend_effective = "native"
        self._stats.error_reason = ""
        self._fallback_message = "Recovered native renderer after transient OpenGL error."
        self._stats.fallback_message = self._fallback_message
        try:
            if self._packet.total_panels > 0:
                self._bridge.set_scene(self._packet.as_dict())
                self._sync_native_runtime_state()
                self._loaded_holes = 0
                self._target_holes = int(self._packet.total_holes)
                self._upload_timer.start()
            return True
        except Exception as exc:
            self._activate_cpu_fallback("context_init_failed", str(exc), emit_signal=False)
            return False

    def _rebuild_panel_geometry_from_meta(self, push_native: bool) -> None:
        if not self._packet.panel_fold_meta:
            return
        panel_boxes, panel_mat_ids, panel_layout_rc = build_panel_boxes_from_fold_meta(
            self._packet.panel_fold_meta,
            float(self._packet.thickness_m),
            float(self._back_lip_gap_mm),
        )
        self._packet.panel_boxes = panel_boxes
        self._packet.panel_mat_ids = panel_mat_ids
        self._packet.panel_layout_rc = panel_layout_rc
        self._refresh_scene_anchor_from_current_geometry()
        if not push_native or not self._native_active:
            return
        panel_boxes_flat = self._flatten_rows(self._packet.panel_boxes, 6)
        panel_layout_rc_flat = self._flatten_int_rows(self._packet.panel_layout_rc, 2)
        try:
            if self._bridge.set_panel_geometry(
                panel_boxes_flat,
                list(self._packet.panel_mat_ids),
                panel_layout_rc_flat,
                float(self._packet.thickness_m),
            ):
                if len(self._packet.scene_anchor) >= 3 and len(self._packet.scene_extents) >= 3:
                    self._bridge.set_scene_anchor(
                        float(self._packet.scene_anchor[0]),
                        float(self._packet.scene_anchor[1]),
                        float(self._packet.scene_anchor[2]),
                        float(self._packet.scene_extents[0]),
                        float(self._packet.scene_extents[1]),
                        float(self._packet.scene_extents[2]),
                    )
                return
        except Exception:
            pass
        # Compatibility fallback if panel-only API is unavailable.
        self._bridge.set_scene(self._packet.as_dict())
        self._loaded_holes = 0
        self._target_holes = int(self._packet.total_holes)
        self._upload_timer.start()

    def _refresh_scene_anchor_from_current_geometry(self) -> None:
        min_x = float("inf")
        min_y = float("inf")
        min_z = float("inf")
        max_x = float("-inf")
        max_y = float("-inf")
        max_z = float("-inf")

        for box in self._packet.panel_boxes:
            x0, y0, z0, x1, y1, z1 = box
            min_x = min(min_x, float(x0))
            min_y = min(min_y, float(y0))
            min_z = min(min_z, float(z0))
            max_x = max(max_x, float(x1))
            max_y = max(max_y, float(y1))
            max_z = max(max_z, float(z1))

        for hole in self._packet.hole_instances:
            if len(hole) < 4:
                continue
            cx, cy, cz, size_m = float(hole[0]), float(hole[1]), float(hole[2]), float(hole[3])
            r = max(1e-6, size_m * 0.5)
            min_x = min(min_x, cx - r)
            min_y = min(min_y, cy - r)
            min_z = min(min_z, cz - max(1e-6, float(self._packet.thickness_m)))
            max_x = max(max_x, cx + r)
            max_y = max(max_y, cy + r)
            max_z = max(max_z, cz)

        for mark in self._packet.mark_instances:
            if len(mark) < 6:
                continue
            _txt, x, y, z, size_m, _panel = mark
            r = max(1e-6, float(size_m) * 0.5)
            min_x = min(min_x, float(x) - r)
            min_y = min(min_y, float(y) - r)
            min_z = min(min_z, float(z) - r)
            max_x = max(max_x, float(x) + r)
            max_y = max(max_y, float(y) + r)
            max_z = max(max_z, float(z) + r)

        if min_x == float("inf"):
            self._packet.scene_bounds = (0.0, 0.0, -0.01, 1.0, 1.0, 0.0)
            self._packet.scene_anchor = (0.5, 0.5, -0.005)
            self._packet.scene_extents = (1.0, 1.0, 0.01)
        else:
            self._packet.scene_bounds = (min_x, min_y, min_z, max_x, max_y, max_z)
            self._packet.scene_anchor = (
                (min_x + max_x) * 0.5,
                (min_y + max_y) * 0.5,
                (min_z + max_z) * 0.5,
            )
            self._packet.scene_extents = (
                max(1e-6, max_x - min_x),
                max(1e-6, max_y - min_y),
                max(1e-6, max_z - min_z),
            )

    def set_color_override(self, color: QtGui.QColor | None, enabled: bool) -> None:
        self._color_override_enabled = bool(enabled and color is not None and color.isValid())
        if self._color_override_enabled and color is not None:
            self._color_override_rgb = (
                float(color.redF()),
                float(color.greenF()),
                float(color.blueF()),
            )
        else:
            self._color_override_rgb = (0.0, 0.0, 0.0)
        if self._native_active:
            self._bridge.set_color_override(
                self._color_override_rgb[0],
                self._color_override_rgb[1],
                self._color_override_rgb[2],
                self._color_override_enabled,
            )
        self._mark_interaction()
        self.update()

    def reset_camera(self) -> None:
        self._yaw_deg = 0.0
        self._pitch_deg = 0.0
        self._roll_deg = 0.0
        self._orbit_q = (0.0, 0.0, 0.0, 1.0)
        self._pan_x = 0.0
        self._pan_y = 0.0
        self._mark_interaction()
        self.set_zoom_factor(1.0)
        self.update()

    def capture_png(self, path: str) -> bool:
        if hasattr(self, "grabFramebuffer"):
            img = self.grabFramebuffer()
            if img.isNull():
                return False
            dpr = max(1.0, float(self.devicePixelRatioF()))
            target_w = int(round(float(self.width()) * dpr))
            target_h = int(round(float(self.height()) * dpr))
            if img.width() < target_w or img.height() < target_h:
                img = img.scaled(
                    max(img.width(), target_w),
                    max(img.height(), target_h),
                    QtCore.Qt.AspectRatioMode.IgnoreAspectRatio,
                    QtCore.Qt.TransformationMode.SmoothTransformation,
                )
            return bool(img.save(path, "PNG"))
        pix = self.grab()
        if pix.isNull():
            return False
        return bool(pix.save(path, "PNG"))

    def wheelEvent(self, event: QtGui.QWheelEvent) -> None:
        delta = event.angleDelta().y()
        if delta == 0:
            return
        self._mark_interaction()
        factor = 1.12 if delta > 0 else (1.0 / 1.12)
        self.set_zoom_factor(self._zoom * factor)
        event.accept()

    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:
        self._last_mouse = event.position().toPoint()
        self._mark_interaction()
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            self._mouse_left = True
            if self._camera_mode == "orbit":
                self._arcball_active = True
                self._arcball_anchor = self._arcball_vector(self._last_mouse)
                self._arcball_q_start = self._orbit_q
        if event.button() in {
            QtCore.Qt.MouseButton.RightButton,
            QtCore.Qt.MouseButton.MiddleButton,
        }:
            self._mouse_right = True

    def mouseReleaseEvent(self, event: QtGui.QMouseEvent) -> None:
        self._mark_interaction()
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            self._mouse_left = False
            self._arcball_active = False
        if event.button() in {
            QtCore.Qt.MouseButton.RightButton,
            QtCore.Qt.MouseButton.MiddleButton,
        }:
            self._mouse_right = False

    def mouseMoveEvent(self, event: QtGui.QMouseEvent) -> None:
        pos = event.position().toPoint()
        dx = float(pos.x() - self._last_mouse.x())
        dy = float(pos.y() - self._last_mouse.y())
        self._last_mouse = pos

        if self._mouse_left:
            self._mark_interaction()
            if self._camera_mode != "facade_front":
                if event.modifiers() & QtCore.Qt.KeyboardModifier.ShiftModifier:
                    forward = self._quat_rotate(self._orbit_q, (0.0, 0.0, -1.0))
                    droll = self._quat_from_axis_angle(forward, dx * 0.008)
                    self._orbit_q = self._quat_normalize(self._quat_mul(droll, self._orbit_q))
                else:
                    v_cur = self._arcball_vector(pos)
                    dq = self._quat_from_vectors(self._arcball_anchor, v_cur)
                    self._orbit_q = self._quat_normalize(self._quat_mul(dq, self._arcball_q_start))
                    self._arcball_anchor = v_cur
                    self._arcball_q_start = self._orbit_q
            else:
                self._pan_x += dx * 0.0015 / max(0.05, self._zoom)
                self._pan_y -= dy * 0.0015 / max(0.05, self._zoom)
            self.update()
        elif self._mouse_right:
            self._mark_interaction()
            self._pan_x += dx * 0.0015 / max(0.05, self._zoom)
            self._pan_y -= dy * 0.0015 / max(0.05, self._zoom)
            self.update()

    def _render_tick_step(self) -> None:
        if self._packet.total_panels <= 0:
            return
        if self._native_active:
            self._bridge.set_camera_mode(0 if self._camera_mode == "facade_front" else 1)
            self._bridge.set_camera_orbit_q(
                self._orbit_q[0],
                self._orbit_q[1],
                self._orbit_q[2],
                self._orbit_q[3],
                self._distance,
                self._pan_x,
                self._pan_y,
            )
            self._bridge.set_zoom(self._zoom)
            if self._last_frame_ms > 30.0:
                self._chunk_upload = max(20_000, int(self._chunk_upload * 0.8))
            elif 0.0 < self._last_frame_ms < 14.0:
                self._chunk_upload = min(120_000, int(self._chunk_upload * 1.15))
        self.update()

    def _upload_tick(self) -> None:
        if self._target_holes <= 0:
            self._upload_timer.stop()
            return
        if self._native_active:
            uploaded = int(self._bridge.upload_next_chunk(self._chunk_upload))
            if uploaded <= 0:
                self._loaded_holes = self._target_holes
                self._upload_timer.stop()
            else:
                self._loaded_holes = min(self._target_holes, self._loaded_holes + uploaded)
        else:
            step = min(self._chunk_upload, self._target_holes - self._loaded_holes)
            self._loaded_holes += max(0, step)
            if self._loaded_holes >= self._target_holes:
                self._upload_timer.stop()
        self._stats.loaded_holes = int(self._loaded_holes)
        self.statsChanged.emit(self._stats)
        self.update()

    def _layout_offset(self, row: float, col: float) -> tuple[float, float]:
        _ = (row, col)
        return 0.0, 0.0

    def _material_colors(self) -> tuple[QtGui.QColor, QtGui.QColor]:
        preset = self._material_map.get(self._material_id) or self._material_map["aluminum"]
        base = QtGui.QColor(*preset.base_color)
        if self._color_override_enabled:
            tint = QtGui.QColor.fromRgbF(*self._color_override_rgb)
            base = QtGui.QColor(
                int((base.red() * 0.45) + (tint.red() * 0.55)),
                int((base.green() * 0.45) + (tint.green() * 0.55)),
                int((base.blue() * 0.45) + (tint.blue() * 0.55)),
            )
        return base.lighter(102), base.darker(116)

    def _project_point(
        self,
        x: float,
        y: float,
        z: float,
        cx: float,
        cy: float,
        cz: float,
        scale: float,
    ) -> tuple[QtCore.QPointF, float]:
        px = x - cx
        py = y - cy
        pz = z - cz

        if self._camera_mode == "facade_front":
            sx = (self.width() * 0.5) + ((px + self._pan_x) * scale)
            sy = (self.height() * 0.5) + ((py + self._pan_y) * scale)
            return QtCore.QPointF(float(sx), float(sy)), float(pz)

        rel = (px, py, pz)
        rel_rot = self._quat_rotate(self._quat_conjugate(self._orbit_q), rel)
        d = 4.2 + (self._distance * 3.6)
        f = d / max(0.25, (d - rel_rot[2]))
        sx = (self.width() * 0.5) + ((rel_rot[0] + self._pan_x) * scale * f)
        sy = (self.height() * 0.55) - ((rel_rot[1] + self._pan_y) * scale * f)
        return QtCore.QPointF(float(sx), float(sy)), float(rel_rot[2])

    def _compute_bounds(self) -> tuple[float, float, float, float, float, float] | None:
        if len(self._packet.scene_extents) >= 3 and len(self._packet.scene_anchor) >= 3:
            ew = max(1e-6, float(self._packet.scene_extents[0]))
            eh = max(1e-6, float(self._packet.scene_extents[1]))
            ed = max(1e-6, float(self._packet.scene_extents[2]))
            cx = float(self._packet.scene_anchor[0])
            cy = float(self._packet.scene_anchor[1])
            cz = float(self._packet.scene_anchor[2])
            return (
                cx - (ew * 0.5),
                cy - (eh * 0.5),
                cz - (ed * 0.5),
                cx + (ew * 0.5),
                cy + (eh * 0.5),
                cz + (ed * 0.5),
            )
        if not self._packet.panel_boxes:
            return None
        min_x = float("inf")
        min_y = float("inf")
        min_z = float("inf")
        max_x = float("-inf")
        max_y = float("-inf")
        max_z = float("-inf")
        for i, box in enumerate(self._packet.panel_boxes):
            row, col = (0, 0)
            if i < len(self._packet.panel_layout_rc):
                row, col = self._packet.panel_layout_rc[i]
            ox, oy = self._layout_offset(float(row), float(col))
            x0, y0, z0, x1, y1, z1 = box
            min_x = min(min_x, x0 + ox)
            min_y = min(min_y, y0 + oy)
            min_z = min(min_z, z0)
            max_x = max(max_x, x1 + ox)
            max_y = max(max_y, y1 + oy)
            max_z = max(max_z, z1)
        return min_x, min_y, min_z, max_x, max_y, max_z

    def _build_draw_boxes(self) -> list[_DrawBox]:
        if not self._packet.panel_boxes:
            return []
        bounds = self._compute_bounds()
        if bounds is None:
            return []
        min_x, min_y, min_z, max_x, max_y, max_z = bounds
        scene_w = max(1e-6, max_x - min_x)
        scene_h = max(1e-6, max_y - min_y)
        scale = min(self.width() * 0.86 / scene_w, self.height() * 0.78 / scene_h)
        if self._camera_mode == "facade_front":
            scale *= max(0.05, self._zoom)
        else:
            scale *= math.sqrt(max(0.05, self._zoom))
        cx = (min_x + max_x) * 0.5
        cy = (min_y + max_y) * 0.5
        cz = (min_z + max_z) * 0.5

        items: list[_DrawBox] = []
        for i, box in enumerate(self._packet.panel_boxes):
            row, col = (0, 0)
            if i < len(self._packet.panel_layout_rc):
                row, col = self._packet.panel_layout_rc[i]
            ox, oy = self._layout_offset(float(row), float(col))
            x0, y0, z0, x1, y1, z1 = box
            top_pts: list[QtCore.QPointF] = []
            depths: list[float] = []
            for vx, vy, vz in (
                (x0 + ox, y0 + oy, z1),
                (x1 + ox, y0 + oy, z1),
                (x1 + ox, y1 + oy, z1),
                (x0 + ox, y1 + oy, z1),
            ):
                pt, d = self._project_point(vx, vy, vz, cx, cy, cz, scale)
                top_pts.append(pt)
                depths.append(d)
            mat_id = int(self._packet.panel_mat_ids[i]) if i < len(self._packet.panel_mat_ids) else 0
            items.append(
                _DrawBox(poly=top_pts, depth=sum(depths) / max(1, len(depths)), is_flange=(mat_id == 1))
            )
        items.sort(key=lambda it: it.depth)
        return items

    def _draw_holes(self, painter: QtGui.QPainter, background: QtGui.QColor) -> None:
        holes = self._packet.hole_instances
        if not holes or self._loaded_holes <= 0:
            return
        bounds = self._compute_bounds()
        if bounds is None:
            return
        min_x, min_y, min_z, max_x, max_y, max_z = bounds
        scene_w = max(1e-6, max_x - min_x)
        scene_h = max(1e-6, max_y - min_y)
        scale = min(self.width() * 0.86 / scene_w, self.height() * 0.78 / scene_h)
        if self._camera_mode == "facade_front":
            scale *= max(0.05, self._zoom)
        else:
            scale *= math.sqrt(max(0.05, self._zoom))
        cx = (min_x + max_x) * 0.5
        cy = (min_y + max_y) * 0.5
        cz = (min_z + max_z) * 0.5

        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        cut_brush = QtGui.QBrush(background)
        rim_pen = QtGui.QPen(QtGui.QColor(34, 42, 52, 160))
        rim_pen.setWidthF(0.5)

        limit = min(int(self._loaded_holes), len(holes))
        for i in range(limit):
            hx, hy, hz, size_m, shape_id, _panel_idx, row, col = holes[i]
            ox, oy = self._layout_offset(float(row), float(col))
            center, depth = self._project_point(float(hx + ox), float(hy + oy), float(hz), cx, cy, cz, scale)
            if self._camera_mode == "facade_front":
                d = max(0.35, float(size_m) * scale)
            else:
                d = max(0.35, float(size_m) * scale * (4.2 / max(0.6, 4.2 - depth)))
            if d < 0.5:
                painter.setPen(rim_pen)
                painter.drawPoint(center)
                painter.setPen(QtCore.Qt.PenStyle.NoPen)
                continue
            rect = QtCore.QRectF(center.x() - d * 0.5, center.y() - d * 0.5, d, d)
            painter.setBrush(cut_brush)
            painter.setPen(QtCore.Qt.PenStyle.NoPen)
            sid = int(shape_id)
            if sid == 1:
                painter.drawRect(rect)
                painter.setPen(rim_pen)
                painter.drawRect(rect)
                painter.setPen(QtCore.Qt.PenStyle.NoPen)
            elif sid == 2:
                poly = QtGui.QPolygonF(
                    [
                        QtCore.QPointF(center.x(), rect.top()),
                        QtCore.QPointF(rect.right(), center.y()),
                        QtCore.QPointF(center.x(), rect.bottom()),
                        QtCore.QPointF(rect.left(), center.y()),
                    ]
                )
                painter.drawPolygon(poly)
                painter.setPen(rim_pen)
                painter.drawPolygon(poly)
                painter.setPen(QtCore.Qt.PenStyle.NoPen)
            elif sid == 3:
                poly = QtGui.QPolygonF(
                    [
                        QtCore.QPointF(center.x(), rect.top()),
                        QtCore.QPointF(rect.right(), rect.bottom()),
                        QtCore.QPointF(rect.left(), rect.bottom()),
                    ]
                )
                painter.drawPolygon(poly)
                painter.setPen(rim_pen)
                painter.drawPolygon(poly)
                painter.setPen(QtCore.Qt.PenStyle.NoPen)
            elif sid == 4:
                slot_w = rect.width() * 1.4
                slot_h = max(0.35, rect.height() * 0.48)
                slot = QtCore.QRectF(
                    center.x() - (slot_w * 0.5),
                    center.y() - (slot_h * 0.5),
                    slot_w,
                    slot_h,
                )
                painter.drawRoundedRect(slot, slot_h * 0.5, slot_h * 0.5)
                painter.setPen(rim_pen)
                painter.drawRoundedRect(slot, slot_h * 0.5, slot_h * 0.5)
                painter.setPen(QtCore.Qt.PenStyle.NoPen)
            elif sid == 5:
                tab_w = rect.width() * 1.2
                tab_h = max(0.35, rect.height() * 0.66)
                tab = QtCore.QRectF(
                    center.x() - (tab_w * 0.5),
                    center.y() - (tab_h * 0.5),
                    tab_w,
                    tab_h,
                )
                painter.drawRect(tab)
                painter.setPen(rim_pen)
                painter.drawRect(tab)
                painter.setPen(QtCore.Qt.PenStyle.NoPen)
            else:
                painter.drawEllipse(rect)
                painter.setPen(rim_pen)
                painter.drawEllipse(rect)
                painter.setPen(QtCore.Qt.PenStyle.NoPen)

    def _paint_cpu_fallback(self, painter: QtGui.QPainter) -> None:
        bg_top = QtGui.QColor("#f3f6fa")
        bg_bot = QtGui.QColor("#e5ebf2")
        grad = QtGui.QLinearGradient(0.0, 0.0, 0.0, float(self.height()))
        grad.setColorAt(0.0, bg_top)
        grad.setColorAt(1.0, bg_bot)
        painter.fillRect(self.rect(), grad)

        if self._packet.total_panels <= 0:
            painter.setPen(QtGui.QColor("#36414d"))
            painter.drawText(
                self.rect(),
                QtCore.Qt.AlignmentFlag.AlignCenter,
                "Installation View\nNo panel scene loaded.",
            )
            return

        draw_boxes = self._build_draw_boxes()
        core_color, flange_color = self._material_colors()
        painter.setPen(QtGui.QPen(QtCore.Qt.PenStyle.NoPen))
        for box in draw_boxes:
            shadow = QtGui.QPolygonF([QtCore.QPointF(p.x() + 8.0, p.y() + 6.0) for p in box.poly])
            painter.setBrush(QtGui.QColor(52, 60, 70, 32))
            painter.drawPolygon(shadow)
        for box in draw_boxes:
            fill = flange_color if box.is_flange else core_color
            painter.setBrush(fill)
            painter.setPen(QtGui.QPen(fill.darker(140), 1.0))
            painter.drawPolygon(QtGui.QPolygonF(box.poly))
        self._draw_holes(painter, bg_top)
