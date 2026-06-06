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
