from __future__ import annotations

import os
from dataclasses import dataclass

from PySide6 import QtWidgets, QtCore

from app_ui.app.contracts import PipelineConfig, ScenePacket
from app_ui.app.services.pipeline_service import (
    clamp_max_size_to_cell_size,
    build_3d_scene_data,
    build_panels_geometry_only_from_config,
    build_panels_with_halftone_from_config,
    collect_pipeline_config,
    panel_thickness_m,
    solid_threshold_value,
    pipeline_config_signature,
)
from app_ui.app.services.auto_settings import (
    AutoHalftoneSettings,
    recommend_auto_halftone_settings,
)
from app_ui.widgets.image_crop_dialog import (
    IMAGE_FILE_FILTER,
    FootprintDialog,
    ImageCropDialog,
    ImagePlacementState,
    ImageOpenDialog,
    render_image_placement,
)
from preview_performance import recommend_preview_cell_size


@dataclass(slots=True)
class _PreparedImagePlacement:
    source_path: str
    crop_path: str
    footprint_w_m: float
    footprint_h_m: float
    placement_state: ImagePlacementState
    source: str
    settings: AutoHalftoneSettings | None
    auto_settings_error: str = ""


class PipelineMixin:
    def _panel_thickness_m(self) -> float:
        return panel_thickness_m(self)

    def _collect_pipeline_config(self) -> PipelineConfig:
        self._apply_preview_workload_guard()
        return collect_pipeline_config(self)

    def _apply_preview_workload_guard(self) -> None:
        try:
            facade_w_m = self._f(self.facade_w_edit, "Facade width (m)")
            facade_h_m = self._f(self.facade_h_edit, "Facade height (m)")
            cell_size_mm = self._f(self.cell_size_edit, "Cell size (mm)")
            dpi = self._f(self.dpi_edit, "DPI")
            grid_mode = self.grid_mode_combo.currentText()
        except Exception:
            return

        adjustment = recommend_preview_cell_size(
            facade_w_m,
            facade_h_m,
            cell_size_mm,
            grid_mode,
            dpi=dpi,
        )
        if adjustment is None:
            auto_value = getattr(self, "_preview_auto_cell_size_mm", None)
            if auto_value is not None and abs(cell_size_mm - float(auto_value)) > 1e-9:
                self._preview_auto_cell_size_mm = None
                self._set_preview_guard_warning("")
            return

        blocker = QtCore.QSignalBlocker(self.cell_size_edit)
        try:
            self.cell_size_edit.setText(f"{adjustment.adjusted_cell_size_mm:.1f}")
        finally:
            del blocker

        self._preview_auto_cell_size_mm = adjustment.adjusted_cell_size_mm
        warning = (
            f"Cell size adjusted {adjustment.original_cell_size_mm:.1f} -> "
            f"{adjustment.adjusted_cell_size_mm:.1f} mm to keep preview at "
            f"{adjustment.adjusted_cells:,} cells (limit {adjustment.max_cells:,}; "
            f"requested {adjustment.original_cells:,})."
        )
        self._set_preview_guard_warning(warning)
        warning_key = (
            adjustment.original_cell_size_mm,
            adjustment.adjusted_cell_size_mm,
            adjustment.original_cells,
        )
        if getattr(self, "_last_preview_guard_log_key", None) != warning_key:
            self._last_preview_guard_log_key = warning_key
            self.log(f"WARNING: {warning}")

    def _sync_halftone_size_bounds(self) -> None:
        if not hasattr(self, "cell_size_edit") or not hasattr(self, "max_size_edit"):
            return
        try:
            cell_size_mm = self._f(self.cell_size_edit, "Cell size (mm)")
            max_size_mm = self._f(self.max_size_edit, "Max size (mm)")
            clamped_max_mm = clamp_max_size_to_cell_size(cell_size_mm, max_size_mm)
        except Exception:
            return
        if abs(clamped_max_mm - max_size_mm) <= 1e-9:
            return
        blocker = QtCore.QSignalBlocker(self.max_size_edit)
        try:
            self.max_size_edit.setText(f"{clamped_max_mm:.6g}")
        finally:
            del blocker

    def _sync_solid_threshold_controls(self) -> None:
        if not hasattr(self, "solid_threshold_slider"):
            return
        threshold = solid_threshold_value(self)
        slider_value = int(round(threshold * 100.0))
        if hasattr(self, "solid_threshold_slider"):
            slider_blocker = QtCore.QSignalBlocker(self.solid_threshold_slider)
            try:
                self.solid_threshold_slider.setValue(slider_value)
            finally:
                del slider_blocker
        if hasattr(self, "solid_threshold_spinbox"):
            spin_blocker = QtCore.QSignalBlocker(self.solid_threshold_spinbox)
            try:
                self.solid_threshold_spinbox.setValue(threshold)
            finally:
                del spin_blocker
        if hasattr(self, "solid_threshold_label"):
            self.solid_threshold_label.setText(f"{threshold:.2f}")

    def _set_preview_guard_warning(self, message: str) -> None:
        self._preview_guard_warning = str(message or "")
        label = getattr(self, "status_preview_warning", None)
        if label is not None:
            label.setText(self._preview_guard_warning)
            label.setVisible(bool(self._preview_guard_warning))
        if self._preview_guard_warning and hasattr(self, "status"):
            self.status.showMessage(self._preview_guard_warning)

    def _create_with_busy_indicator(self, key: str, message: str, factory):
        self._begin_busy_task(
            key,
            message,
            disable_actions=False,
            cancellable=False,
        )
        QtWidgets.QApplication.processEvents()
        try:
            return factory()
        finally:
            self._end_busy_task(key)

    def _build_panels_geometry_only_from_config(self, cfg: PipelineConfig):
        return build_panels_geometry_only_from_config(cfg)

    def _build_panels_with_halftone_from_config(
        self,
        cfg: PipelineConfig,
        preview_mode: bool = False,
        cancelled=None,
    ):
        return build_panels_with_halftone_from_config(
            cfg,
            preview_mode=preview_mode,
            app=self,
            cancelled=cancelled,
        )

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
            self.solid_threshold_spinbox,
            self.solid_threshold_slider,
            self.edge_margin_edit,
            self.size_step_combo,
            self.size_step_custom_edit,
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
            self.solid_threshold_spinbox.setValue(float(settings.solid_threshold))
            self.solid_threshold_slider.setValue(int(round(settings.solid_threshold * 100.0)))
            self.edge_margin_edit.setText(f"{settings.edge_margin_mm:.6g}")
            self._set_combo_text(self.size_step_combo, settings.size_step)
            self.size_step_custom_edit.setText(f"{settings.size_step_custom_mm:.6g}")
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

        self._sync_halftone_size_bounds()
        self.on_size_step_mode_changed(self.size_step_combo.currentText())
        self._sync_solid_threshold_controls()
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

    def _prepare_image_sizing_result(
        self,
        *,
        source_path: str,
        footprint_w_m: float,
        footprint_h_m: float,
        placement_state: ImagePlacementState,
        source: str,
        dpi: float,
    ) -> _PreparedImagePlacement:
        crop_path = render_image_placement(
            source_path,
            placement_state,
            dpi=max(dpi, 0.001),
        )
        auto_settings_error = ""
        try:
            settings = recommend_auto_halftone_settings(
                crop_path,
                facade_w_m=footprint_w_m,
                facade_h_m=footprint_h_m,
            )
        except Exception as exc:
            settings = None
            auto_settings_error = str(exc)
        return _PreparedImagePlacement(
            source_path=source_path,
            crop_path=crop_path,
            footprint_w_m=footprint_w_m,
            footprint_h_m=footprint_h_m,
            placement_state=placement_state,
            source=source,
            settings=settings,
            auto_settings_error=auto_settings_error,
        )

    def browse_image(self):
        dialog = ImageOpenDialog(
            self,
            initial_dir=getattr(self, "_last_image_dir", ""),
            recent_paths=getattr(self, "_recent_image_paths", []),
        )
        if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return
        if dialog.selected_path:
            self._accept_new_image_path(dialog.selected_path, source="selected")

    def _apply_image_sizing_result(
        self,
        *,
        source_path: str,
        crop_path: str,
        footprint_w_m: float,
        footprint_h_m: float,
        placement_state: ImagePlacementState,
        source: str,
        settings: AutoHalftoneSettings | None = None,
    ) -> None:
        self._source_image_path = source_path
        self._image_placement_state = placement_state
        self.image_path = crop_path
        self.img_path_edit.setText(crop_path)

        self.facade_w_edit.setText(f"{footprint_w_m:.6g}")
        self.facade_h_edit.setText(f"{footprint_h_m:.6g}")
        self._image_fit_mode = "Stretch/Squeeze"

        self._offset_x_m = 0.0
        self._offset_y_m = 0.0
        self.offset_x_edit.setText("0")
        self.offset_y_edit.setText("0")
        self.move_image_checkbox.setChecked(False)
        self.move_image_checkbox.setEnabled(False)
        self.offset_x_edit.setEnabled(False)
        self.offset_y_edit.setEnabled(False)
        if hasattr(self, "act_edit_crop"):
            self.act_edit_crop.setEnabled(True)
        if hasattr(self, "act_reset_image_placement"):
            self.act_reset_image_placement.setEnabled(True)
        if hasattr(self, "_last_image_dir"):
            self._last_image_dir = os.path.dirname(source_path)
            self._settings.setValue("ui/last_image_dir", self._last_image_dir)
        self._remember_recent_path("ui/recent_image_paths", "_recent_image_paths", source_path)
        self.log(f"Image {source}: {source_path}")
        self.log(f"Image placement applied: {crop_path}")
        if settings is not None:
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
        else:
            self.status.showMessage("Auto settings skipped")

        self.update_preview_only()

    def _finalize_image_sizing_result_async(
        self,
        *,
        source_path: str,
        footprint_w_m: float,
        footprint_h_m: float,
        placement_state: ImagePlacementState,
        source: str,
    ) -> bool:
        try:
            dpi = self._f(self.dpi_edit, "DPI")
        except Exception:
            dpi = 30.0
        prepared_result: _PreparedImagePlacement | None = None

        def _job(_token):
            return self._prepare_image_sizing_result(
                source_path=source_path,
                footprint_w_m=footprint_w_m,
                footprint_h_m=footprint_h_m,
                placement_state=placement_state,
                source=source,
                dpi=dpi,
            )

        def _done(prepared: _PreparedImagePlacement) -> None:
            nonlocal prepared_result
            prepared_result = prepared

        def _on_finished() -> None:
            if prepared_result is None:
                return
            if prepared_result.auto_settings_error:
                self.log(f"WARNING: auto settings failed: {prepared_result.auto_settings_error}")
            self._apply_image_sizing_result(
                source_path=prepared_result.source_path,
                crop_path=prepared_result.crop_path,
                footprint_w_m=prepared_result.footprint_w_m,
                footprint_h_m=prepared_result.footprint_h_m,
                placement_state=prepared_result.placement_state,
                source=prepared_result.source,
                settings=prepared_result.settings,
            )

        started = self._start_background_task(
            "Image Placement",
            "Preparing image placement...",
            _job,
            _done,
            show_modal_progress=True,
            replace_running_same_task=False,
            task_key="Image Placement",
            set_ui_busy=True,
            on_finished=_on_finished,
        )
        if not started:
            self.status.showMessage("A task is already running")
        return started

    def prompt_for_startup_image(self) -> None:
        if self.img_path_edit.text().strip():
            return
        dialog = ImageOpenDialog(
            self,
            initial_dir=getattr(self, "_last_image_dir", ""),
            recent_paths=getattr(self, "_recent_image_paths", []),
        )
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
        footprint_dialog = FootprintDialog(
            self,
            default_width_m=max(default_w, 0.001),
            default_height_m=max(default_h, 0.001),
        )
        if footprint_dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            self.status.showMessage("Image selection canceled")
            return False

        footprint_w_m = footprint_dialog.footprint_width_m
        footprint_h_m = footprint_dialog.footprint_height_m

        dialog = self._create_with_busy_indicator(
            "Image Crop",
            "Loading image for crop...",
            lambda: ImageCropDialog(
                path,
                self,
                default_width_m=footprint_w_m,
                default_height_m=footprint_h_m,
                dpi=max(dpi, 0.001),
            ),
        )
        if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            self.status.showMessage("Image placement canceled")
            return False

        return self._finalize_image_sizing_result_async(
            source_path=path,
            footprint_w_m=footprint_w_m,
            footprint_h_m=footprint_h_m,
            placement_state=dialog.placement_state,
            source=source,
        )

    def edit_crop(self) -> bool:
        source_path = str(getattr(self, "_source_image_path", "") or "").strip()
        if not source_path:
            source_path = self.img_path_edit.text().strip()
        if not source_path or not os.path.isfile(source_path):
            self.status.showMessage("Select an image first")
            return False

        try:
            default_w = self._f(self.facade_w_edit, "Footprint width (m)")
            default_h = self._f(self.facade_h_edit, "Footprint height (m)")
            dpi = self._f(self.dpi_edit, "DPI")
        except Exception:
            default_w = 1.0
            default_h = 1.0
            dpi = 30.0
        footprint_dialog = FootprintDialog(
            self,
            default_width_m=max(default_w, 0.001),
            default_height_m=max(default_h, 0.001),
        )
        if footprint_dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            self.status.showMessage("Crop edit canceled")
            return False

        footprint_w_m = footprint_dialog.footprint_width_m
        footprint_h_m = footprint_dialog.footprint_height_m

        dialog = self._create_with_busy_indicator(
            "Image Crop",
            "Loading image for crop...",
            lambda: ImageCropDialog(
                source_path,
                self,
                default_width_m=footprint_w_m,
                default_height_m=footprint_h_m,
                dpi=max(dpi, 0.001),
                placement_state=getattr(self, "_image_placement_state", None),
            ),
        )
        if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            self.status.showMessage("Crop edit canceled")
            return False

        return self._finalize_image_sizing_result_async(
            source_path=source_path,
            footprint_w_m=footprint_w_m,
            footprint_h_m=footprint_h_m,
            placement_state=dialog.placement_state,
            source="edited",
        )

    def reset_image_placement(self) -> bool:
        source_path = str(getattr(self, "_source_image_path", "") or "").strip()
        if not source_path:
            source_path = self.img_path_edit.text().strip()
        if not source_path or not os.path.isfile(source_path):
            self.status.showMessage("Select an image first")
            return False

        try:
            footprint_w_m = self._f(self.facade_w_edit, "Footprint width (m)")
            footprint_h_m = self._f(self.facade_h_edit, "Footprint height (m)")
            dpi = self._f(self.dpi_edit, "DPI")
        except Exception:
            footprint_w_m = 1.0
            footprint_h_m = 1.0
            dpi = 30.0

        dialog = self._create_with_busy_indicator(
            "Image Crop",
            "Loading image for crop...",
            lambda: ImageCropDialog(
                source_path,
                self,
                default_width_m=max(footprint_w_m, 0.001),
                default_height_m=max(footprint_h_m, 0.001),
                dpi=max(dpi, 0.001),
                placement_state=None,
            ),
        )
        if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            self.status.showMessage("Placement reset canceled")
            return False

        started = self._finalize_image_sizing_result_async(
            source_path=source_path,
            footprint_w_m=footprint_w_m,
            footprint_h_m=footprint_h_m,
            placement_state=dialog.placement_state,
            source="reset",
        )
        if started:
            self.status.showMessage("Image placement reset")
        return started

    def browse_output(self):
        start_dir = getattr(self, "_last_output_dir", "") or self.output_dir_edit.text().strip() or ""
        path = QtWidgets.QFileDialog.getExistingDirectory(self, "Select output folder", start_dir)
        if path:
            self.output_dir_edit.setText(path)
            self._last_output_dir = path
            self._settings.setValue("ui/last_output_dir", path)
            self._remember_recent_path("ui/recent_output_dirs", "_recent_output_dirs", path)
            self.log(f"Output dir: {path}")

    def _build_panels_with_halftone(self, preview_mode: bool = False):
        cfg = self._collect_pipeline_config()
        self._offset_x_m = float(cfg.offset_x_m)
        self._offset_y_m = float(cfg.offset_y_m)
        self._last_mounting_spec = cfg.mount_spec
        panels, grid, logs, _image_info = self._build_panels_with_halftone_from_config(
            cfg,
            preview_mode=preview_mode,
        )
        for msg in logs:
            self.log(msg)
        return panels, grid
