from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np
from PIL import Image


PREVIEW_MAX_CELLS = 400_000
CELL_SIZE_STEP_MM = 0.1
INTEGRAL_IMAGE_MAX_PIXELS = 12_000_000


@dataclass(frozen=True, slots=True)
class CellSizeAdjustment:
    original_cell_size_mm: float
    adjusted_cell_size_mm: float
    original_cells: int
    adjusted_cells: int
    max_cells: int


def estimate_halftone_cells(
    facade_w_m: float,
    facade_h_m: float,
    cell_size_m: float,
    grid_mode: str = "square",
    dpi: float | None = None,
) -> int:
    if facade_w_m <= 0 or facade_h_m <= 0 or cell_size_m <= 0:
        return 0

    if dpi is not None and dpi > 0:
        facade_w = max(1, int(round((facade_w_m * 1000.0 / 25.4) * dpi)))
        facade_h = max(1, int(round((facade_h_m * 1000.0 / 25.4) * dpi)))
        cell_size = max(1, int(round((cell_size_m * 1000.0 / 25.4) * dpi)))
    else:
        facade_w = facade_w_m
        facade_h = facade_h_m
        cell_size = cell_size_m

    rows = max(1, math.ceil(facade_h / cell_size))
    even_cols = max(1, math.ceil(facade_w / cell_size))
    if str(grid_mode).strip().lower() != "staggered":
        return rows * even_cols

    even_rows = (rows + 1) // 2
    odd_rows = rows // 2
    if dpi is not None and dpi > 0:
        odd_offset = int(cell_size) // 2
        odd_width = max(0, int(facade_w) - odd_offset)
    else:
        odd_width = max(0.0, facade_w - cell_size * 0.5)
    odd_cols = math.ceil(odd_width / cell_size) if odd_width > 0 else 0
    return even_rows * even_cols + odd_rows * odd_cols


def recommend_preview_cell_size(
    facade_w_m: float,
    facade_h_m: float,
    cell_size_mm: float,
    grid_mode: str = "square",
    max_cells: int = PREVIEW_MAX_CELLS,
    dpi: float | None = None,
) -> CellSizeAdjustment | None:
    original_cells = estimate_halftone_cells(
        facade_w_m,
        facade_h_m,
        cell_size_mm / 1000.0,
        grid_mode,
        dpi,
    )
    if original_cells <= max_cells:
        return None

    approximate_m = math.sqrt((facade_w_m * facade_h_m) / float(max_cells))
    adjusted_mm = max(cell_size_mm, approximate_m * 1000.0)
    adjusted_mm = math.ceil(adjusted_mm / CELL_SIZE_STEP_MM) * CELL_SIZE_STEP_MM

    adjusted_cells = estimate_halftone_cells(
        facade_w_m,
        facade_h_m,
        adjusted_mm / 1000.0,
        grid_mode,
        dpi,
    )
    while adjusted_cells > max_cells:
        adjusted_mm = round(adjusted_mm + CELL_SIZE_STEP_MM, 10)
        adjusted_cells = estimate_halftone_cells(
            facade_w_m,
            facade_h_m,
            adjusted_mm / 1000.0,
            grid_mode,
            dpi,
        )

    return CellSizeAdjustment(
        original_cell_size_mm=float(cell_size_mm),
        adjusted_cell_size_mm=float(adjusted_mm),
        original_cells=int(original_cells),
        adjusted_cells=int(adjusted_cells),
        max_cells=int(max_cells),
    )


class GrayImageSampler:
    def __init__(
        self,
        image: Image.Image,
        *,
        integral_max_pixels: int = INTEGRAL_IMAGE_MAX_PIXELS,
    ) -> None:
        self.array = np.asarray(image, dtype=np.uint8)
        if self.array.ndim != 2:
            raise ValueError("GrayImageSampler requires a grayscale image.")

        self.integral: np.ndarray | None = None
        if self.array.size <= max(0, int(integral_max_pixels)):
            height, width = self.array.shape
            integral = np.zeros((height + 1, width + 1), dtype=np.uint64)
            np.cumsum(
                self.array,
                axis=0,
                dtype=np.uint64,
                out=integral[1:, 1:],
            )
            np.cumsum(
                integral[1:, 1:],
                axis=1,
                dtype=np.uint64,
                out=integral[1:, 1:],
            )
            self.integral = integral

    @property
    def uses_integral_image(self) -> bool:
        return self.integral is not None

    def mean(self, x0: int, y0: int, x1: int, y1: int) -> float:
        height, width = self.array.shape
        x0 = max(0, min(width, int(x0)))
        x1 = max(x0, min(width, int(x1)))
        y0 = max(0, min(height, int(y0)))
        y1 = max(y0, min(height, int(y1)))
        area = (x1 - x0) * (y1 - y0)
        if area <= 0:
            return 0.0

        if self.integral is None:
            return float(self.array[y0:y1, x0:x1].mean())

        integral = self.integral
        total = (
            int(integral[y1, x1])
            - int(integral[y0, x1])
            - int(integral[y1, x0])
            + int(integral[y0, x0])
        )
        return float(total) / float(area)
