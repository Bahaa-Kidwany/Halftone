from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Protocol

from PIL import Image

from halftone_core import generate_halftone_for_facade
from preview_performance import GrayImageSampler


@dataclass(slots=True)
class HalftoneRunReport:
    strategy_id: str
    candidate_count: int


class HalftoneStrategy(Protocol):
    strategy_id: str

    def generate(
        self,
        *,
        facade_img: Image.Image,
        panels: list,
        cfg,
        min_size_mm: float,
        max_size_mm: float,
        cancelled=None,
        image_sampler: GrayImageSampler | None = None,
    ) -> HalftoneRunReport:
        ...


class GridVariableSizeStrategy:
    strategy_id = "grid_variable_size"

    def generate(
        self,
        *,
        facade_img: Image.Image,
        panels: list,
        cfg,
        min_size_mm: float,
        max_size_mm: float,
        cancelled=None,
        image_sampler: GrayImageSampler | None = None,
    ) -> HalftoneRunReport:
        # Determine the effective DPI since the image might have been downscaled (capped) to prevent decompression bomb warnings/errors.
        # Compute the expected pixel width at the original requested DPI:
        orig_w_px = max(1, int(round((cfg.facade_w_m * 1000.0 / 25.4) * cfg.dpi)))
        actual_w_px, actual_h_px = facade_img.size
        # The effective DPI scales proportionally with the actual vs expected pixel width.
        effective_dpi = cfg.dpi * (actual_w_px / orig_w_px) if orig_w_px > 0 else cfg.dpi

        generate_halftone_for_facade(
            facade_img=facade_img,
            facade_w_m=cfg.facade_w_m,
            facade_h_m=cfg.facade_h_m,
            dpi=effective_dpi,
            cell_size_m=cfg.cell_size_m,
            min_size_m=min_size_mm / 1000.0,
            max_size_m=max_size_mm / 1000.0,
            dark_big=cfg.dark_big,
            shape_type=cfg.shape_choice,
            panels=panels,
            curve_type=cfg.curve_type,
            gamma=cfg.gamma,
            grid_mode=cfg.grid_mode,
            shape_strategy=cfg.shape_strategy,
            edge_margin_m=cfg.edge_margin_m,
            size_step_mm=cfg.size_step_mm,
            solid_threshold=cfg.solid_threshold,
            cancelled=cancelled,
            image_sampler=image_sampler,
        )
        candidate_count = sum(len(p.shapes) for p in panels)
        return HalftoneRunReport(
            strategy_id=self.strategy_id,
            candidate_count=candidate_count,
        )


class HalftoneStrategyRegistry:
    def __init__(self) -> None:
        self._balanced = GridVariableSizeStrategy()

    def get(self, _mode: str = "Balanced") -> HalftoneStrategy:
        return self._balanced
