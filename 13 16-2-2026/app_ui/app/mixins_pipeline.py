from __future__ import annotations

from PySide6 import QtWidgets, QtCore

from app_ui.app.contracts import PipelineConfig, ScenePacket
from app_ui.app.services.pipeline_service import (
    build_3d_scene_data,
    build_panels_geometry_only_from_config,
    build_panels_with_halftone_from_config,
    collect_pipeline_config,
    panel_thickness_m,
    pipeline_config_signature,
)
from app_ui.app.services.auto_settings import (
    AutoHalftoneSettings,
    recommend_auto_halftone_settings,
)
from app_ui.widgets.image_crop_dialog import IMAGE_FILE_FILTER, ImageCropDialog, ImageOpenDialog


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

    def _set_combo_text(self, combo: QtWidgets.QComboBox, text: str) -> None:
        idx = combo.findText(text)
        if idx >= 0:
            combo.setCurrentIndex(idx)

    def _apply_auto_halftone_settings(
        self,
        settings: AutoHalftoneSettings,
        *,
        trigger_preview: bool,
    ) -> None:
        live_was_enabled = bool(getattr(self, "_live_preview_enabled", False))
        if hasattr(self, "_live_preview_enabled"):
            self._live_preview_enabled = False

        widgets = [
            self.facade_w_edit,
            self.facade_h_edit,
            self.dpi_edit,
            self.panel_mode_combo,
            self.std_panel_combo,
            self.custom_panel_w_edit,
            self.custom_panel_h_edit,
            self.panel_thickness_edit,
            self.flange_all_edit,
            self.cell_size_edit,
            self.min_size_edit,
            self.max_size_edit,
            self.shape_combo,
            self.dark_big_checkbox,
            self.stock_combo,
            self.curve_type_combo,
            self.gamma_edit,
            self.grid_mode_combo,
            self.shape_strategy_combo,
            self.solid_threshold_slider,
            self.edge_margin_edit,
            self.size_step_combo,
            self.size_step_custom_edit,
            self.mode_select_combo,
            self.mode_auto_select_checkbox,
            self.mode_lock_checkbox,
            self.safety_enable_checkbox,
            self.safety_policy_combo,
            self.safety_min_web_edit,
            self.safety_mount_keepout_edit,
            self.safety_max_open_ratio_edit,
            self.safety_kerf_edit,
        ]
        blockers = [QtCore.QSignalBlocker(w) for w in widgets if w is not None]
        try:
            self.facade_w_edit.setText(f"{settings.facade_w_m:.6g}")
            self.facade_h_edit.setText(f"{settings.facade_h_m:.6g}")
            self.dpi_edit.setText(f"{settings.dpi:.6g}")
            self._set_combo_text(self.panel_mode_combo, settings.panel_mode)
            self._set_combo_text(self.std_panel_combo, settings.std_panel)
            self.custom_panel_w_edit.setText(f"{settings.custom_panel_w_m:.6g}")
            self.custom_panel_h_edit.setText(f"{settings.custom_panel_h_m:.6g}")
            self.panel_thickness_edit.setText(f"{settings.panel_thickness_mm:.6g}")
            self.flange_all_edit.setText(f"{settings.flange_mm:.6g}")
            self.cell_size_edit.setText(f"{settings.cell_size_mm:.6g}")
            self.min_size_edit.setText(f"{settings.min_size_mm:.6g}")
            self.max_size_edit.setText(f"{settings.max_size_mm:.6g}")
            self._set_combo_text(self.shape_combo, settings.shape)
            self.dark_big_checkbox.setChecked(bool(settings.dark_big))
            self._set_combo_text(self.stock_combo, settings.stock)
            self._set_combo_text(self.curve_type_combo, settings.curve_type)
            self.gamma_edit.setText(f"{settings.gamma:.6g}")
            self._set_combo_text(self.grid_mode_combo, settings.grid_mode)
            self._set_combo_text(self.shape_strategy_combo, settings.shape_strategy)
            self.solid_threshold_slider.setValue(int(round(settings.solid_threshold * 100.0)))
            self.edge_margin_edit.setText(f"{settings.edge_margin_mm:.6g}")
            self._set_combo_text(self.size_step_combo, settings.size_step)
            self.size_step_custom_edit.setText(f"{settings.size_step_custom_mm:.6g}")
            self._set_combo_text(self.mode_select_combo, settings.mode_selected)
            self.mode_auto_select_checkbox.setChecked(bool(settings.mode_auto_select))
            self.mode_lock_checkbox.setChecked(bool(settings.mode_lock))
            self.safety_enable_checkbox.setChecked(bool(settings.safety_enabled))
            self._set_combo_text(self.safety_policy_combo, settings.safety_policy)
            self.safety_min_web_edit.setText(f"{settings.safety_min_web_mm:.6g}")
            self.safety_mount_keepout_edit.setText(f"{settings.safety_mount_keepout_mm:.6g}")
            self.safety_max_open_ratio_edit.setText(f"{settings.safety_max_open_ratio:.6g}")
            self.safety_kerf_edit.setText(f"{settings.safety_kerf_mm:.6g}")
        finally:
            del blockers
            if hasattr(self, "_live_preview_enabled"):
                self._live_preview_enabled = live_was_enabled

        self.on_size_step_mode_changed(self.size_step_combo.currentText())
        self.on_solid_threshold_changed(self.solid_threshold_slider.value())
        self._apply_mode_controls_state()
        if trigger_preview:
            self.update_preview_only()

    def _build_and_apply_auto_halftone_settings(
        self,
        image_path: str,
        facade_w_m: float,
        facade_h_m: float,
    ) -> bool:
        try:
            settings = recommend_auto_halftone_settings(
                image_path,
                facade_w_m=facade_w_m,
                facade_h_m=facade_h_m,
            )
        except Exception as exc:
            self.status.showMessage("Auto settings skipped")
            self.log(f"WARNING: auto settings failed: {exc}")
            return False

        self._auto_halftone_settings = settings
        self._apply_auto_halftone_settings(settings, trigger_preview=False)
        self.log(
            "Auto settings -> "
            f"cell={settings.cell_size_mm:.1f}mm, "
            f"min={settings.min_size_mm:.1f}mm, "
            f"max={settings.max_size_mm:.1f}mm, "
            f"mode={settings.mode_selected}, "
            f"facade={settings.facade_w_m:.3g} x {settings.facade_h_m:.3g}m"
        )
        for note in settings.notes:
            self.log(f"Auto note -> {note}")
        return True

    def browse_image(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Select image", "", IMAGE_FILE_FILTER
        )
        if path:
            self._accept_new_image_path(path, source="selected")

    def prompt_for_startup_image(self) -> None:
        dialog = ImageOpenDialog(self)
        if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            self.status.showMessage("No startup image selected")
            return
        if dialog.selected_path:
            self._accept_new_image_path(dialog.selected_path, source="selected")

    def _accept_new_image_path(self, path: str, source: str) -> bool:
        try:
            default_w = self._f(self.facade_w_edit, "Facade width (m)")
            default_h = self._f(self.facade_h_edit, "Facade height (m)")
            dpi = self._f(self.dpi_edit, "DPI")
        except Exception:
            default_w = 1.0
            default_h = 1.0
            dpi = 30.0

        dialog = ImageCropDialog(
            path,
            self,
            default_width_m=max(default_w, 0.001),
            default_height_m=max(default_h, 0.001),
            dpi=max(dpi, 0.001),
        )
        if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            self.status.showMessage("Image selection canceled")
            return False

        self.image_path = dialog.crop_path
        self.img_path_edit.setText(dialog.crop_path)
        selected_w_m = dialog.selected_width_m
        selected_h_m = dialog.selected_height_m
        self.facade_w_edit.setText(f"{selected_w_m:.6g}")
        self.facade_h_edit.setText(f"{selected_h_m:.6g}")
        self._offset_x_m = 0.0
        self._offset_y_m = 0.0
        self.offset_x_edit.setText("0")
        self.offset_y_edit.setText("0")
        self.move_image_checkbox.setChecked(False)
        self.move_image_checkbox.setEnabled(False)
        self.offset_x_edit.setEnabled(False)
        self.offset_y_edit.setEnabled(False)
        self.log(f"Image {source}: {path}")
        self.log(f"Crop applied: {dialog.crop_path}")
        self._build_and_apply_auto_halftone_settings(
            dialog.crop_path,
            selected_w_m,
            selected_h_m,
        )
        self.update_preview_only()
        return True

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
