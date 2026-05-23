from __future__ import annotations

from PySide6 import QtWidgets

from app_ui.app.contracts import PipelineConfig, ScenePacket
from app_ui.app.services.pipeline_service import (
    build_3d_scene_data,
    build_panels_geometry_only_from_config,
    build_panels_with_halftone_from_config,
    collect_pipeline_config,
    panel_thickness_m,
    pipeline_config_signature,
)


class PipelineMixin:
    def _panel_thickness_m(self) -> float:
        return panel_thickness_m(self)

    def _collect_pipeline_config(self) -> PipelineConfig:
        return collect_pipeline_config(self)

    def _build_panels_geometry_only_from_config(self, cfg: PipelineConfig):
        return build_panels_geometry_only_from_config(cfg)

    def _build_panels_with_halftone_from_config(
        self,
        cfg: PipelineConfig,
        preview_mode: bool = False,
    ):
        return build_panels_with_halftone_from_config(cfg, preview_mode=preview_mode)

    def _build_panels_geometry_only(self):
        cfg = self._collect_pipeline_config()
        return self._build_panels_geometry_only_from_config(cfg)

    def _build_3d_scene_data(self, panels: list, thickness_m: float, spacing_m: float) -> ScenePacket:
        return build_3d_scene_data(panels, thickness_m, spacing_m)

    def _pipeline_config_signature(self, cfg: PipelineConfig) -> str:
        return pipeline_config_signature(cfg)

    def browse_image(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Select image", "", "Images (*.png *.jpg *.jpeg *.bmp)"
        )
        if path:
            self.image_path = path
            self.img_path_edit.setText(path)
            self.log(f"Image: {path}")

    def browse_output(self):
        path = QtWidgets.QFileDialog.getExistingDirectory(self, "Select output folder", "")
        if path:
            self.output_dir_edit.setText(path)
            self.log(f"Output dir: {path}")

    def _build_panels_with_halftone(self, preview_mode: bool = False):
        cfg = self._collect_pipeline_config()
        self._offset_x_m = float(cfg.offset_x_m)
        self._offset_y_m = float(cfg.offset_y_m)
        self._last_mounting_spec = cfg.mount_spec
        panels, grid, logs = self._build_panels_with_halftone_from_config(
            cfg,
            preview_mode=preview_mode,
        )
        for msg in logs:
            self.log(msg)
        return panels, grid
