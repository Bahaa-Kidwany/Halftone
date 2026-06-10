from __future__ import annotations

from dataclasses import dataclass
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
        generate_halftone_for_facade(
            facade_img=facade_img,
            facade_w_m=cfg.facade_w_m,
            facade_h_m=cfg.facade_h_m,
            dpi=cfg.dpi,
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
