from __future__ import annotations

from array import array
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Any


def native_renderer_enabled_by_default() -> bool:
    return False


@dataclass(slots=True)
class NativeInitStatus:
    ok: bool = False
    reason: str = "native_auto"
    detail: str = ""
    gpu_vendor: str = ""
    gpu_renderer: str = ""
    gpu_version: str = ""
    gpu_caps_reported: bool = False
    hardware_accelerated: bool = False
    software_renderer_detected: bool = False


class NativeViewerBridge:
    def __init__(self, enabled: bool | None = None) -> None:
        self._mod = None
        self._handle: int | None = None
        self.available = False
        self.last_error = ""
        self.last_error_reason = ""
        self.init_status = NativeInitStatus()

        if enabled is None:
            enabled = native_renderer_enabled_by_default()

        if not enabled:
            self.last_error_reason = "disabled"
            self.last_error = "native renderer disabled"
            self.init_status = NativeInitStatus(
                ok=False,
                reason=self.last_error_reason,
                detail=self.last_error,
            )
            return

        try:
            import native_viewer  # type: ignore

            self._mod = native_viewer
            self._handle = int(native_viewer.create_renderer())
            self.available = self._handle > 0
            if not self.available:
                self._set_error("context_init_failed", "native renderer handle is invalid")
                return
            self.init_status = NativeInitStatus(ok=True, reason="native_auto")
            self._refresh_stats_metadata()
        except ModuleNotFoundError as exc:  # pragma: no cover - depends on local env
            detail = str(exc) or "native_viewer module is missing"
            mismatch_detail = self._module_mismatch_detail()
            if mismatch_detail:
                detail = f"{detail}. {mismatch_detail}"
            self._set_error("module_missing", detail)
        except Exception as exc:  # pragma: no cover - depends on local env
            self._set_error(self._classify_import_error(exc), str(exc))

    @property
    def handle(self) -> int:
        return int(self._handle or 0)

    def _set_error(self, reason: str, detail: str) -> None:
        self.available = False
        self.last_error_reason = str(reason or "native_unavailable")
        self.last_error = str(detail or "native renderer unavailable")
        self.init_status = NativeInitStatus(
            ok=False,
            reason=self.last_error_reason,
            detail=self.last_error,
        )

    def _classify_import_error(self, exc: Exception) -> str:
        text = str(exc).strip().lower()
        if "dll load failed" in text or "procedure could not be found" in text:
            return "driver_incompatible"
        if "opengl" in text or "wgl" in text or "context" in text:
            return "context_init_failed"
        return "native_import_failed"

    def _module_mismatch_detail(self) -> str:
        try:
            runtime_dir = Path(__file__).resolve().parents[2]
            native_files = sorted(runtime_dir.glob("native_viewer*.pyd"))
        except Exception:
            native_files = []
        if not native_files:
            return ""
        current_tag = f"cp{sys.version_info.major}{sys.version_info.minor}"
        if any(current_tag in p.name.lower() for p in native_files):
            return ""
        names = ", ".join(p.name for p in native_files)
        return (
            f"Current Python is {sys.version_info.major}.{sys.version_info.minor}, "
            f"but available native modules are: {names}"
        )

    def _normalize_stats(self, stats: dict[str, Any]) -> dict[str, Any]:
        out = dict(stats)
        out["gpu_caps_reported"] = (
            "hardware_accelerated" in out
            or "software_renderer_detected" in out
            or "gpu_vendor" in out
            or "gpu_renderer" in out
            or "gpu_version" in out
        )
        out["error_reason"] = str(out.get("error_reason", "") or "")
        out["gpu_vendor"] = str(out.get("gpu_vendor", "") or "")
        out["gpu_renderer"] = str(out.get("gpu_renderer", "") or "")
        out["gpu_version"] = str(out.get("gpu_version", "") or "")
        out["hardware_accelerated"] = bool(out.get("hardware_accelerated", False))
        out["software_renderer_detected"] = bool(out.get("software_renderer_detected", False))
        return out

    def _refresh_stats_metadata(self) -> None:
        if not self.available or self._mod is None or self._handle is None:
            return
        try:
            raw = dict(self._mod.get_stats(int(self._handle)))
        except Exception:
            return
        stats = self._normalize_stats(raw)
        self.init_status = NativeInitStatus(
            ok=self.available,
            reason="native_auto",
            detail="",
            gpu_vendor=stats["gpu_vendor"],
            gpu_renderer=stats["gpu_renderer"],
            gpu_version=stats["gpu_version"],
            gpu_caps_reported=bool(stats["gpu_caps_reported"]),
            hardware_accelerated=stats["hardware_accelerated"],
            software_renderer_detected=stats["software_renderer_detected"],
        )

    def _coerce_runtime_result(self, raw_stats: dict[str, Any]) -> dict[str, Any]:
        stats = self._normalize_stats(raw_stats)
        if not bool(stats.get("ok", False)):
            self.last_error_reason = stats["error_reason"] or "native_runtime_failed"
            self.last_error = str(stats.get("error", "") or "native render failed")
            return stats
        if stats["gpu_caps_reported"] and (
            stats["software_renderer_detected"] or not stats["hardware_accelerated"]
        ):
            stats["ok"] = False
            stats["error_reason"] = "software_gl_detected"
            stats["error"] = (
                f"software OpenGL renderer detected: {stats['gpu_renderer'] or stats['gpu_vendor'] or 'unknown'}"
            )
            self.last_error_reason = stats["error_reason"]
            self.last_error = str(stats["error"])
            return stats
        self.init_status = NativeInitStatus(
            ok=True,
            reason="native_auto",
            detail="",
            gpu_vendor=stats["gpu_vendor"],
            gpu_renderer=stats["gpu_renderer"],
            gpu_version=stats["gpu_version"],
            gpu_caps_reported=bool(stats["gpu_caps_reported"]),
            hardware_accelerated=stats["hardware_accelerated"],
            software_renderer_detected=stats["software_renderer_detected"],
        )
        return stats

    def close(self) -> None:
        if not self.available or self._handle is None or self._mod is None:
            return
        try:
            self._mod.destroy_renderer(int(self._handle))
        except Exception:
            pass
        finally:
            self._handle = None
            self.available = False

    def _flatten(self, rows: list[tuple[float, ...]], row_size: int) -> array:
        out = array("f")
        if not rows:
            return out
        for row in rows:
            if len(row) != row_size:
                continue
            out.extend(float(v) for v in row)
        return out

    def set_scene(self, scene_data: dict[str, Any]) -> None:
        if not self.available or self._mod is None or self._handle is None:
            return
        if hasattr(self._mod, "set_scene_installation_v4"):
            front_flat = scene_data.get("panels_front_face_flat")
            if isinstance(front_flat, array):
                panels_front = front_flat
            elif isinstance(front_flat, list):
                panels_front = array("f", (float(v) for v in front_flat))
            else:
                panels_front = self._flatten(list(scene_data.get("panels_front_face", [])), 6)

            returns_flat = scene_data.get("panels_returns_flat")
            if isinstance(returns_flat, array):
                panels_returns = returns_flat
            elif isinstance(returns_flat, list):
                panels_returns = array("f", (float(v) for v in returns_flat))
            else:
                panels_returns = self._flatten(list(scene_data.get("panels_returns", [])), 6)

            perf_flat = scene_data.get("perforation_instances_flat")
            if isinstance(perf_flat, array):
                perforations = perf_flat
            elif isinstance(perf_flat, list):
                perforations = array("f", (float(v) for v in perf_flat))
            else:
                perforations = self._flatten(list(scene_data.get("perforation_instances", [])), 10)

            panel_meta_flat = scene_data.get("panel_meta_flat")
            if isinstance(panel_meta_flat, list):
                panel_meta = [int(v) for v in panel_meta_flat]
            else:
                panel_meta = []
                for row in list(scene_data.get("panel_meta", [])):
                    if len(row) != 4:
                        continue
                    panel_meta.extend(int(v) for v in row)

            anchor = scene_data.get("scene_anchor", (0.0, 0.0, 0.0))
            extents = scene_data.get("scene_extents", (1.0, 1.0, 0.01))
            if not isinstance(anchor, (list, tuple)) or len(anchor) < 3:
                anchor = (0.0, 0.0, 0.0)
            if not isinstance(extents, (list, tuple)) or len(extents) < 3:
                extents = (1.0, 1.0, 0.01)

            self._mod.set_scene_installation_v4(
                int(self._handle),
                panels_front,
                panels_returns,
                panel_meta,
                perforations,
                float(scene_data.get("thickness_m", 0.002)),
                float(anchor[0]),
                float(anchor[1]),
                float(anchor[2]),
                float(extents[0]),
                float(extents[1]),
                float(extents[2]),
            )
            return
        if hasattr(self._mod, "set_scene_installation_v3"):
            front_flat = scene_data.get("panels_front_face_flat")
            if isinstance(front_flat, array):
                panels_front = front_flat
            elif isinstance(front_flat, list):
                panels_front = array("f", (float(v) for v in front_flat))
            else:
                panels_front = self._flatten(list(scene_data.get("panels_front_face", [])), 6)

            returns_flat = scene_data.get("panels_returns_flat")
            if isinstance(returns_flat, array):
                panels_returns = returns_flat
            elif isinstance(returns_flat, list):
                panels_returns = array("f", (float(v) for v in returns_flat))
            else:
                panels_returns = self._flatten(list(scene_data.get("panels_returns", [])), 6)

            perf_flat = scene_data.get("perforation_instances_flat")
            if isinstance(perf_flat, array):
                perforations = perf_flat
            elif isinstance(perf_flat, list):
                perforations = array("f", (float(v) for v in perf_flat))
            else:
                perforations = self._flatten(list(scene_data.get("perforation_instances", [])), 10)

            panel_meta_flat = scene_data.get("panel_meta_flat")
            if isinstance(panel_meta_flat, list):
                panel_meta = [int(v) for v in panel_meta_flat]
            else:
                panel_meta = []
                for row in list(scene_data.get("panel_meta", [])):
                    if len(row) != 4:
                        continue
                    panel_meta.extend(int(v) for v in row)

            self._mod.set_scene_installation_v3(
                int(self._handle),
                panels_front,
                panels_returns,
                panel_meta,
                perforations,
                float(scene_data.get("thickness_m", 0.002)),
            )
            return

        panel_flat = scene_data.get("panel_boxes_flat")
        if isinstance(panel_flat, array):
            panel_boxes = panel_flat
        elif isinstance(panel_flat, list):
            panel_boxes = array("f", (float(v) for v in panel_flat))
        else:
            panel_boxes = self._flatten(list(scene_data.get("panel_boxes", [])), 6)

        hole_flat = scene_data.get("hole_instances_flat")
        if isinstance(hole_flat, array):
            holes = hole_flat
        elif isinstance(hole_flat, list):
            holes = array("f", (float(v) for v in hole_flat))
        else:
            holes = self._flatten(list(scene_data.get("hole_instances", [])), 8)
        thickness_m = float(scene_data.get("thickness_m", 0.002))
        layout_value = 0
        panel_layout_rc_flat = scene_data.get("panel_layout_rc_flat")
        if isinstance(panel_layout_rc_flat, list):
            panel_layout_rc = [int(v) for v in panel_layout_rc_flat]
        else:
            panel_layout_rc = []
        panel_mat_ids_flat = scene_data.get("panel_mat_ids")
        if isinstance(panel_mat_ids_flat, list):
            panel_mat_ids = [int(v) for v in panel_mat_ids_flat]
        else:
            panel_mat_ids = []

        if hasattr(self._mod, "set_scene_flat_v2"):
            self._mod.set_scene_flat_v2(
                int(self._handle),
                panel_boxes,
                panel_mat_ids,
                holes,
                panel_layout_rc,
                float(thickness_m),
                int(layout_value),
            )
        else:
            self._mod.set_scene_flat(
                int(self._handle),
                panel_boxes,
                holes,
                float(thickness_m),
                int(layout_value),
            )

    def upload_next_chunk(self, max_instances: int) -> int:
        if not self.available or self._mod is None or self._handle is None:
            return 0
        try:
            return int(self._mod.upload_next_chunk(int(self._handle), int(max_instances)))
        except Exception:
            return 0

    def set_layout_mode(self, mode: str, spacing_m: float) -> None:
        _ = (mode, spacing_m)
        if not self.available or self._mod is None or self._handle is None:
            return
        if hasattr(self._mod, "set_layout_mode"):
            self._mod.set_layout_mode(int(self._handle), 0, 0.0)

    def set_scene_anchor(
        self,
        anchor_cx: float,
        anchor_cy: float,
        anchor_cz: float,
        extent_w: float,
        extent_h: float,
        extent_d: float,
    ) -> None:
        if not self.available or self._mod is None or self._handle is None:
            return
        if hasattr(self._mod, "set_scene_anchor"):
            self._mod.set_scene_anchor(
                int(self._handle),
                float(anchor_cx),
                float(anchor_cy),
                float(anchor_cz),
                float(extent_w),
                float(extent_h),
                float(extent_d),
            )

    def set_panel_geometry(
        self,
        panel_boxes_flat: list[float] | array,
        panel_mat_ids: list[int],
        panel_layout_rc_flat: list[int],
        thickness_m: float,
    ) -> bool:
        if not self.available or self._mod is None or self._handle is None:
            return False
        if not hasattr(self._mod, "set_panel_geometry_flat_v2"):
            return False
        try:
            self._mod.set_panel_geometry_flat_v2(
                int(self._handle),
                panel_boxes_flat,
                panel_mat_ids,
                panel_layout_rc_flat,
                float(thickness_m),
            )
            return True
        except Exception:
            return False

    def set_material_preset(self, material_id: str) -> None:
        if not self.available or self._mod is None or self._handle is None:
            return
        try:
            self._mod.set_material_preset(int(self._handle), str(material_id))
        except Exception:
            pass

    def set_color_override(self, r: float, g: float, b: float, enabled: bool) -> None:
        if not self.available or self._mod is None or self._handle is None:
            return
        if hasattr(self._mod, "set_color_override"):
            self._mod.set_color_override(
                int(self._handle),
                float(r),
                float(g),
                float(b),
                bool(enabled),
            )

    def set_thickness_params(self, global_mm: float, material_offset_mm: float) -> None:
        if not self.available or self._mod is None or self._handle is None:
            return
        if hasattr(self._mod, "set_thickness_params"):
            self._mod.set_thickness_params(
                int(self._handle),
                float(global_mm),
                float(material_offset_mm),
            )

    def set_camera_mode(self, mode_id: int) -> None:
        if not self.available or self._mod is None or self._handle is None:
            return
        if hasattr(self._mod, "set_camera_mode"):
            self._mod.set_camera_mode(int(self._handle), int(mode_id))

    def set_camera_orbit_q(
        self,
        qx: float,
        qy: float,
        qz: float,
        qw: float,
        distance: float,
        pan_x: float,
        pan_y: float,
    ) -> None:
        if not self.available or self._mod is None or self._handle is None:
            return
        if hasattr(self._mod, "set_camera_orbit_q"):
            self._mod.set_camera_orbit_q(
                int(self._handle),
                float(qx),
                float(qy),
                float(qz),
                float(qw),
                float(distance),
                float(pan_x),
                float(pan_y),
            )
            return
        self.set_camera_orbit(0.0, 0.0, distance, pan_x, pan_y, 0.0)

    def set_camera_orbit(
        self,
        yaw_deg: float,
        pitch_deg: float,
        distance: float,
        pan_x: float,
        pan_y: float,
        roll_deg: float = 0.0,
    ) -> None:
        if not self.available or self._mod is None or self._handle is None:
            return
        if hasattr(self._mod, "set_camera_orbit_v2"):
            self._mod.set_camera_orbit_v2(
                int(self._handle),
                float(yaw_deg),
                float(pitch_deg),
                float(roll_deg),
                float(distance),
                float(pan_x),
                float(pan_y),
            )
            return
        if hasattr(self._mod, "set_camera_orbit"):
            self._mod.set_camera_orbit(
                int(self._handle),
                float(yaw_deg),
                float(pitch_deg),
                float(distance),
                float(pan_x),
                float(pan_y),
            )
            return
        if hasattr(self._mod, "set_camera"):
            self._mod.set_camera(
                int(self._handle),
                float(yaw_deg),
                float(pitch_deg),
                float(distance),
                float(pan_x),
                float(pan_y),
            )

    def set_zoom(self, zoom_factor: float) -> None:
        if not self.available or self._mod is None or self._handle is None:
            return
        if hasattr(self._mod, "set_zoom"):
            self._mod.set_zoom(int(self._handle), float(zoom_factor))

    def render_frame(self, width: int, height: int, mode_flags: int = 0) -> dict[str, Any]:
        if not self.available or self._mod is None or self._handle is None:
            return {
                "ok": False,
                "error": self.last_error or "native renderer unavailable",
                "error_reason": self.last_error_reason or "native_unavailable",
            }
        try:
            raw = dict(self._mod.render_frame(int(self._handle), int(width), int(height), int(mode_flags)))
            return self._coerce_runtime_result(raw)
        except Exception as exc:
            self.last_error_reason = "native_runtime_failed"
            self.last_error = str(exc)
            return {"ok": False, "error": str(exc), "error_reason": self.last_error_reason}

    def get_stats(self) -> dict[str, Any]:
        if not self.available or self._mod is None or self._handle is None:
            return {
                "ok": False,
                "error": self.last_error or "native renderer unavailable",
                "error_reason": self.last_error_reason or "native_unavailable",
                "renderer_version": "none",
                "total_panels": 0,
                "total_holes": 0,
                "loaded_holes": 0,
                "fps": 0.0,
                "frame_time_ms": 0.0,
                "first_frame_ms": 0.0,
                "gpu_vendor": self.init_status.gpu_vendor,
                "gpu_renderer": self.init_status.gpu_renderer,
                "gpu_version": self.init_status.gpu_version,
                "hardware_accelerated": self.init_status.hardware_accelerated,
                "software_renderer_detected": self.init_status.software_renderer_detected,
            }
        try:
            raw = dict(self._mod.get_stats(int(self._handle)))
            return self._normalize_stats(raw)
        except Exception as exc:
            return {
                "ok": False,
                "error": str(exc),
                "error_reason": "native_stats_failed",
                "gpu_vendor": self.init_status.gpu_vendor,
                "gpu_renderer": self.init_status.gpu_renderer,
                "gpu_version": self.init_status.gpu_version,
                "hardware_accelerated": self.init_status.hardware_accelerated,
                "software_renderer_detected": self.init_status.software_renderer_detected,
            }
