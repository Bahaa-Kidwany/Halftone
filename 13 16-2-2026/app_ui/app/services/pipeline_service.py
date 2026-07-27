from __future__ import annotations

import hashlib
import json
import math
import os
import time
from dataclasses import replace
from typing import Any

from PIL import Image
from image_processing import (
    DEFAULT_PREVIEW_MAX_PIXELS,
    ImageFitInfo,
    load_and_fit_image_to_facade,
    meters_to_pixels,
)
from halftone_core import OperationCancelled
from panels import (
    Flange,
    PanelGrid,
    PanelSize,
    RectM,
    compute_panel_grid_material_saving,
    compute_panel_grid_symmetry,
    compute_panel_grid_symmetry_custom,
    generate_mounting_features_for_panels,
    generate_panels_rects,
)
from app_ui.app.contracts import PipelineConfig, ScenePacket
from app_ui.app.services.halftone_modes import HalftoneStrategyRegistry
from app_ui.app.services.constraint_validator import validate_and_apply
from preview_performance import GrayImageSampler, recommend_preview_cell_size


def _signature_value(value):
    if isinstance(value, dict):
        return {str(k): _signature_value(v) for k, v in sorted(value.items(), key=lambda x: str(x[0]))}
    if isinstance(value, (list, tuple)):
        return [_signature_value(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if hasattr(value, "__dict__"):
        return _signature_value(vars(value))
    return str(value)


def pipeline_config_signature(cfg: PipelineConfig) -> str:
    payload = _signature_value(cfg.as_dict())
    image_token = {"exists": False, "mtime_ns": 0, "size": 0}
    if cfg.img_path and os.path.isfile(cfg.img_path):
        try:
            stat = os.stat(cfg.img_path)
            image_token = {
                "exists": True,
                "mtime_ns": int(getattr(stat, "st_mtime_ns", int(stat.st_mtime * 1e9))),
                "size": int(stat.st_size),
            }
        except OSError:
            image_token = {"exists": True, "mtime_ns": 0, "size": 0}
    payload["image_token"] = image_token
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def panel_thickness_m(app) -> float:
    thickness_mm = app._f(app.panel_thickness_edit, "Panel thickness (mm)")
    if thickness_mm <= 0:
        raise ValueError("Panel thickness must be greater than 0.")
    return thickness_mm / 1000.0


def clamp_max_size_to_cell_size(cell_size_mm: float, max_size_mm: float) -> float:
    """Keep the maximum halftone size within the current cell size."""
    if cell_size_mm <= 0:
        raise ValueError("Cell size must be greater than 0.")
    if max_size_mm <= 0:
        raise ValueError("Max size must be greater than 0.")
    return min(float(max_size_mm), float(cell_size_mm))


def normalize_halftone_size_bounds(
    cell_size_mm: float,
    min_size_mm: float,
    max_size_mm: float,
) -> tuple[float, float, float]:
    """Repair halftone size inputs so min <= max <= cell."""
    if cell_size_mm <= 0:
        raise ValueError("Cell size must be greater than 0.")
    if min_size_mm < 0 or max_size_mm <= 0:
        raise ValueError("Min/Max size must be non-negative, and max must be > 0.")

    clamped_max_mm = clamp_max_size_to_cell_size(cell_size_mm, max_size_mm)
    clamped_min_mm = min(float(min_size_mm), clamped_max_mm)
    return float(cell_size_mm), float(clamped_min_mm), float(clamped_max_mm)


def solid_threshold_value(app) -> float:
    if hasattr(app, "solid_threshold_spinbox"):
        return max(0.0, min(1.0, float(app.solid_threshold_spinbox.value())))
    return max(0.0, min(1.0, float(app.solid_threshold_slider.value()) / 100.0))


def _format_pixels(value: int) -> str:
    return f"{int(value):,}"


def _cancel_requested(cancelled) -> bool:
    if cancelled is None:
        return False
    if callable(cancelled):
        return bool(cancelled())
    return bool(cancelled)


def _preview_image_cache_key(cfg: PipelineConfig, preview_mode: bool) -> tuple[Any, ...]:
    image_token = (False, 0, 0)
    if cfg.img_path and os.path.isfile(cfg.img_path):
        try:
            stat = os.stat(cfg.img_path)
            image_token = (
                True,
                int(getattr(stat, "st_mtime_ns", int(stat.st_mtime * 1e9))),
                int(stat.st_size),
            )
        except OSError:
            image_token = (True, 0, 0)
    return (
        preview_mode,
        image_token,
        str(cfg.img_path or ""),
        float(cfg.facade_w_m),
        float(cfg.facade_h_m),
        float(cfg.dpi),
        float(cfg.offset_x_m),
        float(cfg.offset_y_m),
        str(cfg.image_fit_mode or ""),
        int(DEFAULT_PREVIEW_MAX_PIXELS), # Always use consistent max pixel threshold
    )


def _load_facade_image_for_pipeline(
    app,
    cfg: PipelineConfig,
    *,
    preview_mode: bool,
) -> tuple[Image.Image, ImageFitInfo, GrayImageSampler, bool, float]:
    """
    Load facade image while ensuring the image pixels count is strictly capped
    to prevent decompression bomb warnings/errors.
    """
    started = time.perf_counter()
    cache_key = _preview_image_cache_key(cfg, preview_mode)
    cached_key = getattr(app, "_preview_facade_image_cache_key", None)
    cached_image = getattr(app, "_preview_facade_image_cache_image", None)
    cached_info = getattr(app, "_preview_facade_image_cache_info", None)
    cached_sampler = getattr(app, "_preview_facade_image_cache_sampler", None)
    
    # Return cache if available and matches configuration.
    if (
        app is not None
        and cached_key == cache_key
        and cached_image is not None
        and cached_info is not None
        and cached_sampler is not None
    ):
        return cached_image, cached_info, cached_sampler, True, 0.0

    prepared_path = str(getattr(app, "_prepared_crop_image_cache_path", "") or "") if app is not None else ""
    prepared_gray = getattr(app, "_prepared_crop_image_cache_gray", None) if app is not None else None
    
    # If using prepared crop cache from the crop dialog, check if dimensions align (with capping).
    if (
        prepared_gray is not None
        and prepared_path
        and os.path.abspath(prepared_path) == os.path.abspath(str(cfg.img_path or ""))
        and abs(float(cfg.offset_x_m)) <= 1e-9
        and abs(float(cfg.offset_y_m)) <= 1e-9
        and str(cfg.image_fit_mode or "").strip().lower() in {"stretch", "stretch/squeeze", "squeeze", "stretch and squeeze"}
    ):
        expected_w = meters_to_pixels(cfg.facade_w_m, cfg.dpi)
        expected_h = meters_to_pixels(cfg.facade_h_m, cfg.dpi)
        
        # Enforce pixel budget on expected dimensions to align cache check.
        fitted_pixels = expected_w * expected_h
        capped = False
        if fitted_pixels > DEFAULT_PREVIEW_MAX_PIXELS:
            scale = math.sqrt(DEFAULT_PREVIEW_MAX_PIXELS / fitted_pixels)
            expected_w = max(1, int(round(expected_w * scale)))
            expected_h = max(1, int(round(expected_h * scale)))
            capped = True

        if prepared_gray.size == (expected_w, expected_h):
            image = prepared_gray
            info = ImageFitInfo(
                source_width_px=prepared_gray.width,
                source_height_px=prepared_gray.height,
                fitted_width_px=prepared_gray.width,
                fitted_height_px=prepared_gray.height,
                pixel_budget=DEFAULT_PREVIEW_MAX_PIXELS,
                capped=capped,
                decompression_bomb_threshold_exceeded=False,
            )
            sampler = GrayImageSampler(image)
            if app is not None:
                try:
                    app._preview_facade_image_cache_key = cache_key
                    app._preview_facade_image_cache_image = image
                    app._preview_facade_image_cache_info = info
                    app._preview_facade_image_cache_sampler = sampler
                except Exception:
                    pass
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            return image, info, sampler, False, elapsed_ms

    # Always enforce the DEFAULT_PREVIEW_MAX_PIXELS budget limit.
    max_pixels = DEFAULT_PREVIEW_MAX_PIXELS
    image, info = load_and_fit_image_to_facade(
        cfg.img_path,
        cfg.facade_w_m,
        cfg.facade_h_m,
        cfg.dpi,
        cfg.offset_x_m,
        cfg.offset_y_m,
        cfg.image_fit_mode,
        max_pixels=max_pixels,
    )
    sampler = GrayImageSampler(image)
    if app is not None:
        try:
            app._preview_facade_image_cache_key = cache_key
            app._preview_facade_image_cache_image = image
            app._preview_facade_image_cache_info = info
            app._preview_facade_image_cache_sampler = sampler
        except Exception:
            # Cache must never block rendering.
            pass
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    return image, info, sampler, False, elapsed_ms


def build_effective_preview_config(cfg: PipelineConfig) -> tuple[PipelineConfig, str]:
    adjustment = recommend_preview_cell_size(
        cfg.facade_w_m,
        cfg.facade_h_m,
        cfg.cell_size_m * 1000.0,
        cfg.grid_mode,
        dpi=cfg.dpi,
    )
    if adjustment is None:
        effective = replace(
            cfg,
            requested_cell_size_m=cfg.requested_cell_size_m or cfg.cell_size_m,
            mode_resolution="default",
        )
        return effective, ""

    effective_cell_size_m = adjustment.adjusted_cell_size_mm / 1000.0
    warning = (
        f"Preview uses {adjustment.adjusted_cell_size_mm:.1f} mm cells instead of "
        f"{adjustment.original_cell_size_mm:.1f} mm to keep preview at "
        f"{adjustment.adjusted_cells:,} cells (limit {adjustment.max_cells:,}; "
        f"requested {adjustment.original_cells:,})."
    )
    effective = replace(
        cfg,
        cell_size_m=effective_cell_size_m,
        requested_cell_size_m=cfg.requested_cell_size_m or cfg.cell_size_m,
        mode_resolution="preview_guarded",
    )
    return effective, warning


def collect_pipeline_config(app) -> PipelineConfig:
    facade_w_m = app._f(app.facade_w_edit, "Facade width (m)")
    facade_h_m = app._f(app.facade_h_edit, "Facade height (m)")
    dpi = app._f(app.dpi_edit, "DPI")
    if facade_w_m <= 0 or facade_h_m <= 0:
        raise ValueError("Facade width/height must be greater than 0.")
    if dpi <= 0:
        raise ValueError("DPI must be greater than 0.")

    panel_mode = app.panel_mode_combo.currentText()
    std_choice = app.std_panel_combo.currentText()
    if std_choice == "1 x 2":
        std_w, std_h = 1.0, 2.0
    elif std_choice == "1.25 x 2.5":
        std_w, std_h = 1.25, 2.5
    elif std_choice == "1.5 x 3":
        std_w, std_h = 1.5, 3.0
    else:
        std_w = app._f(app.custom_panel_w_edit, "Custom panel width (m)")
        std_h = app._f(app.custom_panel_h_edit, "Custom panel height (m)")
    if std_w <= 0 or std_h <= 0:
        raise ValueError("Panel width/height must be greater than 0.")

    flange_all_mm = app._f(app.flange_all_edit, "Flange (mm)")
    if flange_all_mm < 0:
        raise ValueError("Flange value must be 0 or greater.")

    if panel_mode == "Symmetry (Custom)":
        max_flange_m = max(0.0, min(std_w, std_h) / 2.0 - 0.001)
        max_flange_mm = max_flange_m * 1000.0
        if flange_all_mm > max_flange_mm:
            flange_all_mm = max_flange_mm
            if hasattr(app, "flange_all_edit") and app.flange_all_edit is not None:
                try:
                    app.flange_all_edit.setText(f"{flange_all_mm:.1f}")
                except Exception:
                    pass

    flange_all = flange_all_mm / 1000.0

    offset_x_mm = app._f(app.offset_x_edit, "Offset X (mm)")
    offset_y_mm = app._f(app.offset_y_edit, "Offset Y (mm)")
    offset_x_m = offset_x_mm / 1000.0
    offset_y_m = offset_y_mm / 1000.0
    image_fit_mode = "Stretch/Squeeze"

    cell_size_mm = app._f(app.cell_size_edit, "Cell size (mm)")
    min_size_mm = app._f(app.min_size_edit, "Min size (mm)")
    max_size_mm = app._f(app.max_size_edit, "Max size (mm)")
    if cell_size_mm <= 0:
        raise ValueError("Cell size must be greater than 0.")
    cell_size_mm, min_size_mm, max_size_mm = normalize_halftone_size_bounds(
        cell_size_mm,
        min_size_mm,
        max_size_mm,
    )

    gamma = app._f(app.gamma_edit, "Gamma")
    if gamma <= 0:
        raise ValueError("Gamma must be greater than 0.")

    edge_margin_mm = app._f(app.edge_margin_edit, "Edge margin (mm)")
    if edge_margin_mm < 0:
        raise ValueError("Edge margin must be 0 or greater.")
    edge_margin_m = edge_margin_mm / 1000.0

    spacing_mm = app._f(app.spacing_edit, "Spacing (mm)")
    if spacing_mm < 0:
        raise ValueError("Spacing must be 0 or greater.")
    spacing_m = spacing_mm / 1000.0

    mount_spec = app._build_mounting_spec()

    feature_flags_enabled = False
    feature_flag_mode_system_v1 = False
    mode_selected = "Balanced"
    mode_effective = "Balanced"
    mode_resolution = "default"
    if hasattr(app, "safety_enable_checkbox"):
        safety_enabled = bool(app.safety_enable_checkbox.isChecked())
        safety_policy = str(app.safety_policy_combo.currentText() or "Warn")
        safety_min_web_m = max(0.0, app._f(app.safety_min_web_edit, "Safety min web (mm)") / 1000.0)
        safety_mount_keepout_m = max(0.0, app._f(app.safety_mount_keepout_edit, "Safety mount keepout (mm)") / 1000.0)
        safety_max_open_area_ratio = max(0.0, min(1.0, app._f(app.safety_max_open_ratio_edit, "Safety max open ratio")))
        safety_kerf_m = max(0.0, app._f(app.safety_kerf_edit, "Safety kerf (mm)") / 1000.0)
    else:
        safety_enabled = bool(getattr(app, "_safety_enabled", False))
        safety_policy = str(getattr(app, "_safety_policy", "Warn"))
        safety_min_web_m = max(0.0, float(getattr(app, "_safety_min_web_m", 0.0)))
        safety_mount_keepout_m = max(0.0, float(getattr(app, "_safety_mount_keepout_m", 0.0)))
        safety_max_open_area_ratio = max(0.0, float(getattr(app, "_safety_max_open_area_ratio", 1.0)))
        safety_kerf_m = max(0.0, float(getattr(app, "_safety_kerf_m", 0.0)))

    return PipelineConfig(
        img_path=app.img_path_edit.text().strip(),
        facade_w_m=facade_w_m,
        facade_h_m=facade_h_m,
        dpi=dpi,
        offset_x_m=offset_x_m,
        offset_y_m=offset_y_m,
        image_fit_mode=image_fit_mode,
        panel_mode=panel_mode,
        std_w=std_w,
        std_h=std_h,
        flange_all=flange_all,
        mount_spec=mount_spec,
        cell_size_m=cell_size_mm / 1000.0,
        min_size_mm=min_size_mm,
        max_size_mm=max_size_mm,
        dark_big=app.dark_big_checkbox.isChecked(),
        shape_choice=app.shape_combo.currentText().lower(),
        stock_type=app.stock_combo.currentText(),
        curve_type=app.curve_type_combo.currentText(),
        gamma=gamma,
        grid_mode=app.grid_mode_combo.currentText(),
        shape_strategy=app.shape_strategy_combo.currentText(),
        edge_margin_m=edge_margin_m,
        size_step_mm=app._parse_size_step_mm(),
        solid_threshold=solid_threshold_value(app),
        # Preview and export always sample the same fitted image.
        fast_preview=False,
        spacing_m=spacing_m,
        panel_thickness_m=panel_thickness_m(app),
        view_mode=app.view_mode,
        render_mode=app.render_mode_combo.currentText(),
        requested_cell_size_m=cell_size_mm / 1000.0,
        feature_flags_enabled=feature_flags_enabled,
        feature_flag_mode_system_v1=feature_flag_mode_system_v1,
        mode_selected=mode_selected,
        mode_effective=mode_effective,
        mode_resolution=mode_resolution,
        safety_enabled=safety_enabled,
        safety_policy=safety_policy,
        safety_min_web_m=safety_min_web_m,
        safety_mount_keepout_m=safety_mount_keepout_m,
        safety_max_open_area_ratio=safety_max_open_area_ratio,
        safety_kerf_m=safety_kerf_m,
        export_validation_profile=(
            app.export_validation_profile_combo.currentText()
            if hasattr(app, "export_validation_profile_combo")
            else str(getattr(app, "_export_validation_profile", "Design"))
        ),
        sheet_layout_mode=(
            app.sheet_layout_mode_combo.currentText()
            if hasattr(app, "sheet_layout_mode_combo")
            else str(getattr(app, "_sheet_layout_mode", "Facade Grid"))
        ),
        sheet_width_m=(
            app._f(app.sheet_width_edit, "Sheet width (mm)") / 1000.0
            if hasattr(app, "sheet_width_edit")
            else max(0.001, float(getattr(app, "_sheet_width_m", 3.0)))
        ),
        sheet_height_m=(
            app._f(app.sheet_height_edit, "Sheet height (mm)") / 1000.0
            if hasattr(app, "sheet_height_edit")
            else max(0.001, float(getattr(app, "_sheet_height_m", 1.5)))
        ),
        sheet_allow_rotate=(
            bool(app.sheet_allow_rotate_checkbox.isChecked())
            if hasattr(app, "sheet_allow_rotate_checkbox")
            else bool(getattr(app, "_sheet_allow_rotate", True))
        ),
        show_blue_lines=(
            bool(app.show_blue_lines_checkbox.isChecked())
            if hasattr(app, "show_blue_lines_checkbox")
            else bool(getattr(app, "_show_blue_lines", True))
        ),
    )


def build_panels_geometry_only_from_config(cfg: PipelineConfig) -> tuple[list, PanelGrid]:
    flange_all = cfg.flange_all
    if cfg.panel_mode in ("Symmetry", "Symmetry (Custom)", "Material Saving"):
        max_flange = max(0.0, min(cfg.std_w, cfg.std_h) / 2.0 - 0.001)
        if flange_all > max_flange:
            flange_all = max_flange

    if cfg.panel_mode == "Symmetry":
        grid: PanelGrid = compute_panel_grid_symmetry(
            cfg.facade_w_m, cfg.facade_h_m, cfg.std_w, cfg.std_h, flange_all
        )
    elif cfg.panel_mode == "Symmetry (Custom)":
        grid: PanelGrid = compute_panel_grid_symmetry_custom(
            cfg.facade_w_m, cfg.facade_h_m, cfg.std_w, cfg.std_h, flange_all
        )
    else:
        grid = compute_panel_grid_material_saving(
            cfg.facade_w_m, cfg.facade_h_m, cfg.std_w, cfg.std_h, flange_all
        )
    flange = Flange(
        left_m=flange_all,
        right_m=flange_all,
        top_m=flange_all,
        bottom_m=flange_all,
    )
    panels = generate_panels_rects(grid, cfg.facade_w_m, cfg.facade_h_m, flange)
    return panels, grid


def build_panels_with_halftone_from_config(
    cfg: PipelineConfig,
    preview_mode: bool = False,
    app=None,
    cancelled=None,
) -> tuple[list, PanelGrid, list[str], ImageFitInfo | None]:
    t0 = time.perf_counter()
    logs: list[str] = []
    if not cfg.img_path:
        raise ValueError("Please select an image first.")
    if not os.path.isfile(cfg.img_path):
        raise FileNotFoundError("Image file not found.")

    if _cancel_requested(cancelled):
        raise RuntimeError("Halftone generation canceled")

    cfg.mode_selected = "Balanced"
    cfg.mode_effective = "Balanced"
    cfg.mode_resolution = "default"

    panels, grid = build_panels_geometry_only_from_config(cfg)
    logs.append(
        (
            f"Grid -> rows={grid.rows}, cols={grid.cols}, "
            f"panel_w={grid.panel_size_gross_m.width_m:.3f}m, "
            f"panel_h={grid.panel_size_gross_m.height_m:.3f}m"
        )
    )
    logs.append(
        f"Mode -> selected={cfg.mode_selected}, effective={cfg.mode_effective}, "
        f"resolution={cfg.mode_resolution}"
    )

    if _cancel_requested(cancelled):
        raise RuntimeError("Halftone generation canceled")

    mount_result = generate_mounting_features_for_panels(panels, cfg.mount_spec)
    if cfg.mount_spec.enabled:
        logs.append(
            f"Mounting -> features={mount_result['features']}, marks={mount_result['marks']}"
        )
        warnings = mount_result.get("warnings", [])
        if warnings:
            shown = min(8, len(warnings))
            for warning in warnings[:shown]:
                logs.append(f"WARNING: {warning}")
            if len(warnings) > shown:
                logs.append(f"WARNING: ... {len(warnings) - shown} more mounting warnings")

    min_size_mm = cfg.min_size_mm
    max_size_mm = cfg.max_size_mm
    if cfg.stock_type == "Laser":
        min_size_mm = 10.0
    elif cfg.stock_type == "Punch":
        min_size_mm = 8.0
    if min_size_mm > max_size_mm:
        raise ValueError("Min size must be less than or equal to max size.")

    facade_img, image_info, image_sampler, cache_hit, image_ms = _load_facade_image_for_pipeline(
        app,
        cfg,
        preview_mode=preview_mode,
    )
    if _cancel_requested(cancelled):
        raise RuntimeError("Halftone generation canceled")
    logs.append(
        "Image -> "
        f"source={_format_pixels(image_info.source_pixels)} px "
        f"({image_info.source_width_px}x{image_info.source_height_px}), "
        f"preview={_format_pixels(image_info.fitted_pixels)} px "
        f"({image_info.fitted_width_px}x{image_info.fitted_height_px})"
    )
    if image_info.pixel_budget is not None:
        logs.append(
            "Pillow warning threshold -> "
            f"{_format_pixels(image_info.pixel_budget)} px; "
            f"actual fitted sampling image={_format_pixels(image_info.fitted_pixels)} px; "
            "no resize or cap applied"
        )
    if image_info.decompression_bomb_threshold_exceeded:
        logs.append(
            "WARNING: image exceeds Pillow's decompression-bomb warning threshold "
            f"(source={_format_pixels(image_info.source_pixels)} px, "
            f"fitted={_format_pixels(image_info.fitted_pixels)} px, "
            f"warning starts at={_format_pixels(DEFAULT_PREVIEW_MAX_PIXELS)} px). "
            "The full fitted image is still used; this threshold does not limit export output."
        )
    logs.append(
        "Image sampling -> "
        f"cache_hit={int(cache_hit)}, integral={int(image_sampler.uses_integral_image)}, "
        f"prepare_ms={image_ms:.1f}"
    )

    logs.append("Generating halftone...")
    strategy = HalftoneStrategyRegistry().get(cfg.mode_effective)
    generation_started = time.perf_counter()
    try:
        run_report = strategy.generate(
            facade_img=facade_img,
            panels=panels,
            cfg=cfg,
            min_size_mm=min_size_mm,
            max_size_mm=max_size_mm,
            cancelled=cancelled,
            image_sampler=image_sampler,
        )
    except OperationCancelled as exc:
        raise RuntimeError("Halftone generation canceled") from exc
    logs.append(
        "Strategy -> "
        f"id={run_report.strategy_id}, candidates={run_report.candidate_count}, "
        f"elapsed_ms={(time.perf_counter() - generation_started) * 1000.0:.1f}"
    )
    logs.append("Halftone generation done.")
    validation_started = time.perf_counter()
    validation = validate_and_apply(panels, cfg, cancelled=cancelled)
    validation_ms = (time.perf_counter() - validation_started) * 1000.0
    if cfg.safety_enabled:
        logs.append(
            "Safety -> "
            f"policy={validation.policy}, violations={len(validation.violations)}, "
            f"removed={validation.removed_count}, shrunk={validation.shrunk_count}, "
            f"blocked={int(validation.blocked)}"
        )
        for w in validation.warnings[:12]:
            logs.append(f"SAFETY: {w}")
        if validation.blocked:
            raise ValueError(
                f"Safety validation blocked output ({len(validation.violations)} violations)."
            )
    total_holes = sum(len(p.shapes) for p in panels)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    logs.append(
        "Baseline metrics -> "
        f"panels={len(panels)}, holes={total_holes}, "
        f"elapsed_ms={elapsed_ms:.1f}, validation_ms={validation_ms:.1f}, "
        f"preview_mode={int(bool(preview_mode))}"
    )
    return panels, grid, logs, image_info


def build_panel_boxes_from_fold_meta(
    panel_fold_meta: list[tuple[float, float, float, float, float, float, float, float, int, int]],
    thickness_m: float,
    back_lip_gap_mm: float = 2.0,
) -> tuple[
    list[tuple[float, float, float, float, float, float]],
    list[int],
    list[tuple[int, int]],
]:
    panel_boxes: list[tuple[float, float, float, float, float, float]] = []
    panel_mat_ids: list[int] = []
    panel_layout_rc: list[tuple[int, int]] = []

    bend_w = max(1e-6, float(thickness_m))
    gap_m = max(0.0, float(back_lip_gap_mm)) / 1000.0

    def _append_box(
        x0: float,
        y0: float,
        z0: float,
        x1: float,
        y1: float,
        z1: float,
        mat_id: int,
        row: int,
        col: int,
    ) -> None:
        if (x1 - x0) <= 1e-9 or (y1 - y0) <= 1e-9:
            return
        panel_boxes.append((float(x0), float(y0), float(z0), float(x1), float(y1), float(z1)))
        panel_mat_ids.append(int(mat_id))
        panel_layout_rc.append((int(row), int(col)))

    for item in panel_fold_meta:
        if len(item) < 10:
            continue
        nx0, ny0, nx1, ny1, left, right, top, bottom, row, col = item
        nx0 = float(nx0)
        ny0 = float(ny0)
        nx1 = float(nx1)
        ny1 = float(ny1)
        left = max(0.0, float(left))
        right = max(0.0, float(right))
        top = max(0.0, float(top))
        bottom = max(0.0, float(bottom))
        row_i = int(row)
        col_i = int(col)

        _append_box(nx0, ny0, -thickness_m, nx1, ny1, 0.0, 0, row_i, col_i)

        if left > 1e-9:
            z0 = -(thickness_m + left)
            z1 = -thickness_m
            _append_box(nx0 - bend_w, ny0, z0, nx0, ny1, z1, 1, row_i, col_i)
            lx1 = nx0 - bend_w - gap_m
            lx0 = lx1 - bend_w
            _append_box(lx0, ny0, z0, lx1, ny1, z1, 1, row_i, col_i)

        if right > 1e-9:
            z0 = -(thickness_m + right)
            z1 = -thickness_m
            _append_box(nx1, ny0, z0, nx1 + bend_w, ny1, z1, 1, row_i, col_i)
            rx0 = nx1 + bend_w + gap_m
            rx1 = rx0 + bend_w
            _append_box(rx0, ny0, z0, rx1, ny1, z1, 1, row_i, col_i)

        if top > 1e-9:
            z0 = -(thickness_m + top)
            z1 = -thickness_m
            _append_box(nx0, ny0 - bend_w, z0, nx1, ny0, z1, 1, row_i, col_i)
            ty1 = ny0 - bend_w - gap_m
            ty0 = ty1 - bend_w
            _append_box(nx0, ty0, z0, nx1, ty1, z1, 1, row_i, col_i)

        if bottom > 1e-9:
            z0 = -(thickness_m + bottom)
            z1 = -thickness_m
            _append_box(nx0, ny1, z0, nx1, ny1 + bend_w, z1, 1, row_i, col_i)
            by0 = ny1 + bend_w + gap_m
            by1 = by0 + bend_w
            _append_box(nx0, by0, z0, nx1, by1, z1, 1, row_i, col_i)

    return panel_boxes, panel_mat_ids, panel_layout_rc


def _normalize_scene_xy(
    panel_boxes: list[tuple[float, float, float, float, float, float]],
    hole_instances: list[tuple[float, float, float, float, float, float, float, float]],
    panel_fold_meta: list[tuple[float, float, float, float, float, float, float, float, int, int]],
) -> tuple[
    list[tuple[float, float, float, float, float, float]],
    list[tuple[float, float, float, float, float, float, float, float]],
    list[tuple[float, float, float, float, float, float, float, float, int, int]],
]:
    if not panel_boxes:
        return panel_boxes, hole_instances, panel_fold_meta
    min_x = min(b[0] for b in panel_boxes)
    min_y = min(b[1] for b in panel_boxes)
    if abs(min_x) <= 1e-12 and abs(min_y) <= 1e-12:
        return panel_boxes, hole_instances, panel_fold_meta

    norm_boxes = [
        (
            float(x0 - min_x),
            float(y0 - min_y),
            float(z0),
            float(x1 - min_x),
            float(y1 - min_y),
            float(z1),
        )
        for (x0, y0, z0, x1, y1, z1) in panel_boxes
    ]
    norm_holes = [
        (
            float(cx - min_x),
            float(cy - min_y),
            float(cz),
            float(size),
            float(shape_id),
            float(panel_idx),
            float(row),
            float(col),
        )
        for (cx, cy, cz, size, shape_id, panel_idx, row, col) in hole_instances
    ]
    norm_meta = [
        (
            float(nx0 - min_x),
            float(ny0 - min_y),
            float(nx1 - min_x),
            float(ny1 - min_y),
            float(left),
            float(right),
            float(top),
            float(bottom),
            int(row),
            int(col),
        )
        for (nx0, ny0, nx1, ny1, left, right, top, bottom, row, col) in panel_fold_meta
    ]
    return norm_boxes, norm_holes, norm_meta


def build_3d_scene_data(panels: list, thickness_m: float, spacing_m: float) -> ScenePacket:
    panel_fold_meta: list[tuple[float, float, float, float, float, float, float, float, int, int]] = []
    hole_instances: list[tuple[float, float, float, float, float, float, float, float]] = []
    # Installation viewer uses contiguous panel placement only.
    spacing_m = 0.0
    if panels:
        cols = sorted({int(p.col) for p in panels})
        rows = sorted({int(p.row) for p in panels})

        col_net_width_m: dict[int, float] = {}
        row_net_height_m: dict[int, float] = {}
        for panel in panels:
            col_idx = int(panel.col)
            row_idx = int(panel.row)
            col_net_width_m[col_idx] = max(
                col_net_width_m.get(col_idx, 0.0),
                max(0.0, float(panel.net_rect.w_m)),
            )
            row_net_height_m[row_idx] = max(
                row_net_height_m.get(row_idx, 0.0),
                max(0.0, float(panel.net_rect.h_m)),
            )

        col_origin_m: dict[int, float] = {}
        row_origin_m: dict[int, float] = {}
        x_acc = 0.0
        for col_idx in cols:
            col_origin_m[col_idx] = x_acc
            x_acc += col_net_width_m.get(col_idx, 0.0)
        y_acc = 0.0
        for row_idx in rows:
            row_origin_m[row_idx] = y_acc
            y_acc += row_net_height_m.get(row_idx, 0.0)

        for panel_idx, panel in enumerate(panels):
            g = panel.gross_rect
            n = panel.net_rect
            face_w_m = max(0.0, float(n.w_m))
            face_h_m = max(0.0, float(n.h_m))
            if face_w_m <= 1e-9 or face_h_m <= 1e-9:
                continue

            left = max(0.0, n.x_m - g.x_m)
            right = max(0.0, (g.x_m + g.w_m) - (n.x_m + n.w_m))
            top = max(0.0, n.y_m - g.y_m)
            bottom = max(0.0, (g.y_m + g.h_m) - (n.y_m + n.h_m))

            col_idx = int(panel.col)
            row_idx = int(panel.row)
            x_face0_m = float(col_origin_m.get(col_idx, 0.0))
            y_face0_m = float(row_origin_m.get(row_idx, 0.0))
            x_face1_m = x_face0_m + face_w_m
            y_face1_m = y_face0_m + face_h_m

            panel_fold_meta.append(
                (
                    float(x_face0_m),
                    float(y_face0_m),
                    float(x_face1_m),
                    float(y_face1_m),
                    float(left),
                    float(right),
                    float(top),
                    float(bottom),
                    int(row_idx),
                    int(col_idx),
                )
            )

            for shape in panel.shapes:
                rx_m = float(shape.x_m) - float(n.x_m)
                ry_m = float(shape.y_m) - float(n.y_m)
                if rx_m < -1e-9 or ry_m < -1e-9 or rx_m > face_w_m + 1e-9 or ry_m > face_h_m + 1e-9:
                    continue
                cx_m = x_face0_m + rx_m
                cy_m = y_face0_m + ry_m
                st = shape.shape_type.lower()
                if st == "square":
                    shape_id = 1
                elif st == "diamond":
                    shape_id = 2
                elif st == "triangle":
                    shape_id = 3
                elif st == "hexagon":
                    shape_id = 4
                elif st == "star":
                    shape_id = 5
                else:
                    shape_id = 0
                hole_instances.append(
                    (
                        float(cx_m),
                        float(cy_m),
                        0.0,
                        float(shape.size_m),
                        float(shape_id),
                        float(panel_idx),
                        float(row_idx),
                        float(col_idx),
                    )
                )

    panel_boxes, panel_mat_ids, panel_layout_rc = build_panel_boxes_from_fold_meta(
        panel_fold_meta,
        float(thickness_m),
        2.0,
    )
    panel_boxes, hole_instances, panel_fold_meta = _normalize_scene_xy(
        panel_boxes,
        hole_instances,
        panel_fold_meta,
    )

    return ScenePacket(
        panels=panels,
        thickness_m=float(thickness_m),
        spacing_m=float(spacing_m),
        total_panels=len(panels),
        total_holes=len(hole_instances),
        panel_boxes=panel_boxes,
        panel_mat_ids=panel_mat_ids,
        panel_layout_rc=panel_layout_rc,
        hole_instances=hole_instances,
        panel_fold_meta=panel_fold_meta,
    )
