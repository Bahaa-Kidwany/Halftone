from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence


@dataclass(slots=True)
class MaterialPreset:
    material_id: str
    display_name: str
    family: str
    base_color: tuple[int, int, int]
    metallic: float
    roughness: float
    specular: float
    clearcoat: float = 0.0
    default_thickness_offset_mm: float = 0.0


@dataclass(slots=True)
class InstallationScenePacketV1:
    # V1 canonical packet fields.
    panels_front_face: list[tuple[float, float, float, float, float, float]] = field(default_factory=list)
    panels_returns: list[tuple[float, float, float, float, float, float]] = field(default_factory=list)
    panel_meta: list[tuple[int, int, int, int]] = field(default_factory=list)
    perforation_instances: list[tuple[float, float, float, float, float, float, float, float, float, float]] = (
        field(default_factory=list)
    )
    mark_instances: list[tuple[str, float, float, float, float, int]] = field(default_factory=list)
    scene_bounds: tuple[float, float, float, float, float, float] = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    scene_anchor: tuple[float, float, float] = (0.0, 0.0, 0.0)
    scene_extents: tuple[float, float, float] = (1.0, 1.0, 0.01)
    flange_depths: list[tuple[float, float, float, float]] = field(default_factory=list)
    panel_count: int = 0
    hole_count: int = 0

    # Legacy compatibility fields kept for current canvas/bridge.
    panel_boxes: list[tuple[float, float, float, float, float, float]] = field(default_factory=list)
    hole_instances: list[tuple[float, float, float, float, float, float, float, float]] = (
        field(default_factory=list)
    )
    panel_mat_ids: list[int] = field(default_factory=list)
    panel_layout_rc: list[tuple[int, int]] = field(default_factory=list)
    panel_fold_meta: list[tuple[float, float, float, float, float, float, float, float, int, int]] = (
        field(default_factory=list)
    )
    total_panels: int = 0
    total_holes: int = 0
    thickness_m: float = 0.002
    project_spacing_m: float = 0.0
    layout_mode: str = "installation_auto"
    panel_cols: int = 0
    panel_rows: int = 0

    def as_dict(self) -> dict:
        return {
            "panels_front_face": list(self.panels_front_face),
            "panels_returns": list(self.panels_returns),
            "panel_meta": list(self.panel_meta),
            "perforation_instances": list(self.perforation_instances),
            "mark_instances": list(self.mark_instances),
            "scene_bounds": list(self.scene_bounds),
            "scene_anchor": list(self.scene_anchor),
            "scene_extents": list(self.scene_extents),
            "flange_depths": list(self.flange_depths),
            "panel_count": int(self.panel_count),
            "hole_count": int(self.hole_count),
            "panel_boxes": list(self.panel_boxes),
            "hole_instances": list(self.hole_instances),
            "panel_mat_ids": list(self.panel_mat_ids),
            "panel_layout_rc": list(self.panel_layout_rc),
            "panel_fold_meta": list(self.panel_fold_meta),
            "total_panels": int(self.total_panels),
            "total_holes": int(self.total_holes),
            "thickness_m": float(self.thickness_m),
            "project_spacing_m": float(self.project_spacing_m),
            "layout_mode": str(self.layout_mode),
            "panel_cols": int(self.panel_cols),
            "panel_rows": int(self.panel_rows),
        }


# Backward-compatible alias used by some existing code paths.
ScenePacket = InstallationScenePacketV1


@dataclass(slots=True)
class RenderStats:
    backend: str = "native_auto"
    backend_effective: str = "native"
    renderer_version: str = "installation_v1"
    error_reason: str = ""
    total_panels: int = 0
    total_holes: int = 0
    loaded_holes: int = 0
    fps: float = 0.0
    frame_time_ms: float = 0.0
    first_frame_ms: float = 0.0
    render_w_px: int = 0
    render_h_px: int = 0
    dpr: float = 1.0
    aa_samples: int = 0
    supersample_scale: float = 1.0
    fallback_message: str = ""
    gpu_vendor: str = ""
    gpu_renderer: str = ""
    gpu_version: str = ""
    hardware_accelerated: bool = False
    software_renderer_detected: bool = False
    anchor_cx: float = 0.0
    anchor_cy: float = 0.0
    anchor_cz: float = 0.0
    anchor_locked: bool = False
    camera_pan_world_x: float = 0.0
    camera_pan_world_y: float = 0.0
    camera_mode: str = "orbit"
    view_mode: str = "facade_front"
    layout_mode: str = "zero_gap"
    material_name: str = "Aluminum"


DEFAULT_MATERIALS: Sequence[MaterialPreset] = (
    MaterialPreset(
        material_id="steel",
        display_name="Steel",
        family="Steel",
        base_color=(148, 154, 160),
        metallic=0.88,
        roughness=0.38,
        specular=0.56,
        default_thickness_offset_mm=0.0,
    ),
    MaterialPreset(
        material_id="galvanized_steel",
        display_name="Galvanized Steel",
        family="Steel",
        base_color=(178, 184, 190),
        metallic=0.86,
        roughness=0.34,
        specular=0.58,
        default_thickness_offset_mm=0.1,
    ),
    MaterialPreset(
        material_id="stainless_steel",
        display_name="Stainless Steel",
        family="Stainless",
        base_color=(201, 205, 210),
        metallic=0.96,
        roughness=0.21,
        specular=0.68,
        clearcoat=0.1,
        default_thickness_offset_mm=0.0,
    ),
    MaterialPreset(
        material_id="aluminum",
        display_name="Aluminum",
        family="Aluminum",
        base_color=(196, 201, 206),
        metallic=0.92,
        roughness=0.25,
        specular=0.62,
        default_thickness_offset_mm=0.0,
    ),
    MaterialPreset(
        material_id="acp_white",
        display_name="ACP White",
        family="ACP",
        base_color=(231, 233, 236),
        metallic=0.74,
        roughness=0.42,
        specular=0.52,
        default_thickness_offset_mm=-0.1,
    ),
    MaterialPreset(
        material_id="acp_silver",
        display_name="ACP Silver",
        family="ACP",
        base_color=(193, 197, 203),
        metallic=0.78,
        roughness=0.34,
        specular=0.56,
        default_thickness_offset_mm=-0.1,
    ),
    MaterialPreset(
        material_id="acp_charcoal",
        display_name="ACP Charcoal",
        family="ACP",
        base_color=(86, 93, 102),
        metallic=0.76,
        roughness=0.44,
        specular=0.48,
        default_thickness_offset_mm=-0.1,
    ),
)
