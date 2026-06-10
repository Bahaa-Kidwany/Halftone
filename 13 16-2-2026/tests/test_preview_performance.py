from __future__ import annotations

import math

import numpy as np
from PIL import Image

from image_processing import DEFAULT_PREVIEW_MAX_PIXELS
from preview_performance import (
    PREVIEW_MAX_CELLS,
    GrayImageSampler,
    estimate_halftone_cells,
    recommend_preview_cell_size,
)


def test_preview_uses_pillow_default_warning_threshold():
    assert DEFAULT_PREVIEW_MAX_PIXELS == Image.MAX_IMAGE_PIXELS == 89_478_485


def test_cell_size_below_limit_is_unchanged():
    adjustment = recommend_preview_cell_size(
        facade_w_m=8.0,
        facade_h_m=8.0,
        cell_size_mm=25.0,
        grid_mode="square",
        dpi=30.0,
    )

    assert adjustment is None
    assert estimate_halftone_cells(8.0, 8.0, 0.025, "square") == 102_400


def test_cell_size_is_raised_to_keep_square_grid_under_limit():
    adjustment = recommend_preview_cell_size(
        facade_w_m=8.0,
        facade_h_m=8.0,
        cell_size_mm=5.0,
        grid_mode="square",
        dpi=30.0,
    )

    assert adjustment is not None
    assert adjustment.original_cells > PREVIEW_MAX_CELLS
    assert adjustment.adjusted_cells <= PREVIEW_MAX_CELLS
    assert math.isclose(
        adjustment.adjusted_cell_size_mm * 10,
        round(adjustment.adjusted_cell_size_mm * 10),
        abs_tol=1e-9,
    )


def test_cell_size_is_raised_to_keep_staggered_grid_under_limit():
    adjustment = recommend_preview_cell_size(
        facade_w_m=8.0,
        facade_h_m=8.0,
        cell_size_mm=5.0,
        grid_mode="staggered",
        dpi=30.0,
    )

    assert adjustment is not None
    assert adjustment.adjusted_cells <= PREVIEW_MAX_CELLS
    assert estimate_halftone_cells(
        8.0,
        8.0,
        adjustment.adjusted_cell_size_mm / 1000.0,
        "staggered",
        30.0,
    ) <= PREVIEW_MAX_CELLS


def test_preview_guard_returns_effective_config_without_mutating_requested_settings(mock_app):
    from app_ui.app.services.pipeline_service import (
        build_effective_preview_config,
        collect_pipeline_config,
    )

    mock_app.facade_w_edit.setText("8")
    mock_app.facade_h_edit.setText("8")
    mock_app.dpi_edit.setText("30")
    mock_app.cell_size_edit.setText("5")
    mock_app.min_size_edit.setText("3")
    mock_app.max_size_edit.setText("4")

    cfg = collect_pipeline_config(mock_app)
    preview_cfg, warning = build_effective_preview_config(cfg)

    assert warning
    assert cfg.cell_size_m == 0.005
    assert cfg.requested_cell_size_m == 0.005
    assert preview_cfg.requested_cell_size_m == 0.005
    assert preview_cfg.cell_size_m > cfg.cell_size_m
    assert preview_cfg.mode_resolution == "preview_guarded"
    assert mock_app.cell_size_edit.text() == "5"
    assert mock_app.min_size_edit.text() == "3"
    assert mock_app.max_size_edit.text() == "4"


def test_preview_guard_leaves_under_limit_preview_unchanged(mock_app):
    from app_ui.app.services.pipeline_service import (
        build_effective_preview_config,
        collect_pipeline_config,
    )

    mock_app.facade_w_edit.setText("8")
    mock_app.facade_h_edit.setText("8")
    mock_app.dpi_edit.setText("30")
    mock_app.cell_size_edit.setText("25")

    cfg = collect_pipeline_config(mock_app)
    preview_cfg, warning = build_effective_preview_config(cfg)

    assert warning == ""
    assert preview_cfg.cell_size_m == cfg.cell_size_m
    assert preview_cfg.mode_resolution == "default"


def test_integral_sampler_matches_numpy_slice_means():
    values = np.arange(12 * 9, dtype=np.uint8).reshape((9, 12))
    image = Image.fromarray(values, mode="L")
    sampler = GrayImageSampler(image, integral_max_pixels=1_000_000)

    assert sampler.uses_integral_image is True
    boxes = [
        (0, 0, 12, 9),
        (2, 1, 8, 7),
        (11, 8, 12, 9),
        (0, 4, 5, 9),
    ]
    for x0, y0, x1, y1 in boxes:
        expected = float(values[y0:y1, x0:x1].mean())
        assert math.isclose(sampler.mean(x0, y0, x1, y1), expected, abs_tol=1e-9)


def test_sampler_falls_back_without_changing_results():
    values = np.arange(10 * 10, dtype=np.uint8).reshape((10, 10))
    image = Image.fromarray(values, mode="L")
    sampler = GrayImageSampler(image, integral_max_pixels=1)

    assert sampler.uses_integral_image is False
    assert math.isclose(
        sampler.mean(2, 3, 9, 8),
        float(values[3:8, 2:9].mean()),
        abs_tol=1e-9,
    )
