from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from image_processing import ImageFitInfo
from panels import MountingSpec, PanelGrid


@dataclass(slots=True)
class PipelineConfig:
    img_path: str
    facade_w_m: float
    facade_h_m: float
    dpi: float
    offset_x_m: float
    offset_y_m: float
    image_fit_mode: str
    panel_mode: str
    std_w: float
    std_h: float
    flange_all: float
    mount_spec: MountingSpec
    cell_size_m: float
    min_size_mm: float
    max_size_mm: float
    dark_big: bool
    shape_choice: str
    stock_type: str
    curve_type: str
    gamma: float
    grid_mode: str
    shape_strategy: str
    edge_margin_m: float
    size_step_mm: float
    solid_threshold: float
    fast_preview: bool
    spacing_m: float
    panel_thickness_m: float
    view_mode: str
    render_mode: str
    requested_cell_size_m: float = 0.0
    feature_flags_enabled: bool = False
    feature_flag_mode_system_v1: bool = False
    mode_selected: str = "Balanced"
    mode_effective: str = "Balanced"
    mode_resolution: str = "default"
    safety_enabled: bool = False
    safety_policy: str = "Warn"
    safety_min_web_m: float = 0.0
    safety_mount_keepout_m: float = 0.0
    safety_max_open_area_ratio: float = 1.0
    safety_kerf_m: float = 0.0
    export_validation_profile: str = "Design"
    sheet_layout_mode: str = "Facade Grid"
    sheet_width_m: float = 3.0
    sheet_height_m: float = 1.5
    sheet_allow_rotate: bool = True
    show_blue_lines: bool = True

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ScenePacket:
    panels: list[Any]
    thickness_m: float
    spacing_m: float
    total_panels: int
    total_holes: int
    panel_boxes: list[tuple[float, float, float, float, float, float]] = field(
        default_factory=list
    )
    panel_mat_ids: list[int] = field(default_factory=list)
    panel_layout_rc: list[tuple[int, int]] = field(default_factory=list)
    hole_instances: list[tuple[float, float, float, float, float, float, float, float]] = (
        field(default_factory=list)
    )
    panel_fold_meta: list[tuple[float, float, float, float, float, float, float, float, int, int]] = (
        field(default_factory=list)
    )

    def as_dict(self) -> dict[str, Any]:
        return {
            "panels": self.panels,
            "thickness_m": float(self.thickness_m),
            "spacing_m": float(self.spacing_m),
            "total_panels": int(self.total_panels),
            "total_holes": int(self.total_holes),
            "panel_boxes": self.panel_boxes,
            "panel_mat_ids": self.panel_mat_ids,
            "panel_layout_rc": self.panel_layout_rc,
            "hole_instances": self.hole_instances,
            "panel_fold_meta": self.panel_fold_meta,
        }


@dataclass(slots=True)
class PreviewRequest:
    cfg: PipelineConfig
    source: str
    seq_id: int


@dataclass(slots=True)
class PreviewResult:
    cancelled: bool
    seq_id: int
    source: str
    panels: list[Any] | None = None
    grid: PanelGrid | None = None
    logs: list[str] = field(default_factory=list)
    cfg: PipelineConfig | None = None
    image_info: ImageFitInfo | None = None
    preview_warning: str = ""


@dataclass(slots=True)
class ExportRequest:
    cfg: PipelineConfig
    out_dir: str
    export_mode: str
    export_format: str
    timestamp: str


@dataclass(slots=True)
class ExportResult:
    cancelled: bool
    logs: list[str] = field(default_factory=list)
