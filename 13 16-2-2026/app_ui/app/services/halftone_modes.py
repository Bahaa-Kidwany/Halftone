from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from PIL import Image

from halftone_core import (
    OperationCancelled,
    apply_tone_curve,
    generate_halftone_for_facade,
    gray_to_normalized,
    gray_to_size,
)
from image_processing import meters_to_pixels
from panels import HalftoneShape
from preview_performance import GrayImageSampler


@dataclass(slots=True)
class CandidateHole:
    x_m: float
    y_m: float
    size_m: float
    shape_type: str
    panel_row: int
    panel_col: int


@dataclass(slots=True)
class HalftoneRunReport:
    strategy_id: str
    candidate_count: int


@dataclass(slots=True)
class ModeDecisionTrace:
    selected_mode: str
    effective_mode: str
    resolution: str
    reason: str


def _cancel_requested(cancelled) -> bool:
    if cancelled is None:
        return False
    if callable(cancelled):
        return bool(cancelled())
    return bool(cancelled)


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


class SmoothPhotoStrategy:
    strategy_id = "smooth_photo_blue_noise"

    @staticmethod
    def _clamp(v: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, v))

    @staticmethod
    def _choose_shape_type(g: float, base_shape: str, strategy: str) -> str:
        s = str(base_shape).lower()
        if strategy == "single":
            return s
        t = gray_to_normalized(g)
        if strategy == "by_brightness":
            if t < 0.33:
                return "circle"
            if t < 0.66:
                return "square"
            return "diamond"
        if strategy == "random":
            r = (int(g * 137) + 53) % 100
            if r < 33:
                return "circle"
            if r < 66:
                return "square"
            return "triangle"
        return s

    @staticmethod
    def _inside_edge_margin(panel, cx_m: float, cy_m: float, half_size_m: float, edge_margin_m: float) -> bool:
        net = panel.net_rect
        left_ok = (cx_m - half_size_m) >= (net.x_m + edge_margin_m)
        right_ok = (cx_m + half_size_m) <= (net.x_m + net.w_m - edge_margin_m)
        top_ok = (cy_m - half_size_m) >= (net.y_m + edge_margin_m)
        bottom_ok = (cy_m + half_size_m) <= (net.y_m + net.h_m - edge_margin_m)
        return left_ok and right_ok and top_ok and bottom_ok

    @staticmethod
    def _hash01(i: int, j: int, salt: int) -> float:
        x = (i * 73856093) ^ (j * 19349663) ^ (salt * 83492791)
        x = (x ^ (x >> 13)) * 1274126177
        x = x ^ (x >> 16)
        return (x & 0xFFFFFFFF) / 4294967295.0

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
        if cfg.facade_w_m <= 0 or cfg.facade_h_m <= 0:
            raise ValueError("Facade width/height must be greater than 0.")
        if cfg.dpi <= 0:
            raise ValueError("DPI must be greater than 0.")
        if cfg.cell_size_m <= 0:
            raise ValueError("Cell size must be greater than 0.")

        w_px, h_px = facade_img.size
        cell_px = max(1, meters_to_pixels(cfg.cell_size_m, cfg.dpi))
        px_to_m_x = cfg.facade_w_m / float(w_px)
        px_to_m_y = cfg.facade_h_m / float(h_px)
        sampler = image_sampler or GrayImageSampler(facade_img)
        rows = max(1, (h_px + cell_px - 1) // cell_px)
        cols = max(1, (w_px + cell_px - 1) // cell_px)

        min_size_m = min_size_mm / 1000.0
        max_size_m = max_size_mm / 1000.0
        solid_threshold = self._clamp(float(cfg.solid_threshold), 0.0, 1.0)
        jitter_amp = 0.42 * float(cell_px)

        for r in range(rows):
            if _cancel_requested(cancelled):
                raise OperationCancelled("Halftone generation canceled")
            for c in range(cols):
                if _cancel_requested(cancelled) and c % 4 == 0:
                    raise OperationCancelled("Halftone generation canceled")
                base_x = (c + 0.5) * cell_px
                base_y = (r + 0.5) * cell_px
                jx = (self._hash01(r, c, 11) - 0.5) * 2.0 * jitter_amp
                jy = (self._hash01(r, c, 29) - 0.5) * 2.0 * jitter_amp
                cx_px = self._clamp(base_x + jx, 0.0, float(w_px - 1))
                cy_px = self._clamp(base_y + jy, 0.0, float(h_px - 1))

                ix = int(cx_px)
                iy = int(cy_px)
                s = max(1, int(round(cell_px * 0.25)))
                x0 = max(0, ix - s)
                x1 = min(w_px, ix + s + 1)
                y0 = max(0, iy - s)
                y1 = min(h_px, iy + s + 1)
                if x1 <= x0 or y1 <= y0:
                    continue
                g = sampler.mean(x0, y0, x1, y1)

                t_norm = gray_to_normalized(g)
                if solid_threshold < 1.0 and t_norm >= solid_threshold:
                    continue

                # Tone-driven acceptance for blue-noise-like density control.
                tone = apply_tone_curve(t_norm, curve_type=cfg.curve_type, gamma=cfg.gamma)
                accept_prob = 1.0 - tone
                if self._hash01(r, c, 47) > accept_prob:
                    continue

                size_m = gray_to_size(
                    g,
                    min_size_m=min_size_m,
                    max_size_m=max_size_m,
                    dark_big=bool(cfg.dark_big),
                    curve_type=cfg.curve_type,
                    gamma=cfg.gamma,
                )
                if cfg.size_step_mm > 0:
                    step_m = cfg.size_step_mm / 1000.0
                    if step_m > 0:
                        steps = round((size_m - min_size_m) / step_m)
                        size_m = min_size_m + steps * step_m
                        size_m = self._clamp(size_m, min_size_m, max_size_m)
                if size_m <= 0.0:
                    continue

                cx_m = cx_px * px_to_m_x
                cy_m = cy_px * px_to_m_y
                half_m = size_m / 2.0
                for panel in panels:
                    if not panel.net_rect.contains_point(cx_m, cy_m):
                        continue
                    if cfg.edge_margin_m > 0.0:
                        if not self._inside_edge_margin(panel, cx_m, cy_m, half_m, cfg.edge_margin_m):
                            continue
                    st = self._choose_shape_type(g, cfg.shape_choice, cfg.shape_strategy)
                    panel.shapes.append(HalftoneShape(cx_m, cy_m, size_m, st))
                    break

        return HalftoneRunReport(
            strategy_id=self.strategy_id,
            candidate_count=sum(len(p.shapes) for p in panels),
        )


class ExactToneStrategy:
    strategy_id = "exact_tone_fixed_hole"

    @staticmethod
    def _clamp(v: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, v))

    @staticmethod
    def _inside_edge_margin(panel, cx_m: float, cy_m: float, half_size_m: float, edge_margin_m: float) -> bool:
        net = panel.net_rect
        left_ok = (cx_m - half_size_m) >= (net.x_m + edge_margin_m)
        right_ok = (cx_m + half_size_m) <= (net.x_m + net.w_m - edge_margin_m)
        top_ok = (cy_m - half_size_m) >= (net.y_m + edge_margin_m)
        bottom_ok = (cy_m + half_size_m) <= (net.y_m + net.h_m - edge_margin_m)
        return left_ok and right_ok and bottom_ok and top_ok

    @staticmethod
    def _choose_shape_type(g: float, base_shape: str, strategy: str) -> str:
        s = str(base_shape).lower()
        if strategy == "single":
            return s
        t = gray_to_normalized(g)
        if strategy == "by_brightness":
            if t < 0.33:
                return "circle"
            if t < 0.66:
                return "square"
            return "diamond"
        if strategy == "random":
            r = (int(g * 137) + 53) % 100
            if r < 33:
                return "circle"
            if r < 66:
                return "square"
            return "triangle"
        return s

    @staticmethod
    def _ordered_threshold(r: int, c: int) -> float:
        # 4x4 Bayer matrix normalized to [0,1].
        b4 = (
            (0, 8, 2, 10),
            (12, 4, 14, 6),
            (3, 11, 1, 9),
            (15, 7, 13, 5),
        )
        return (b4[r % 4][c % 4] + 0.5) / 16.0

    @staticmethod
    def _allowed_sizes_m(min_size_mm: float, max_size_mm: float, step_mm: float) -> list[float]:
        min_m = max(0.0, min_size_mm / 1000.0)
        max_m = max(min_m, max_size_mm / 1000.0)
        if step_mm <= 0.0:
            # Fixed single-tool default for exact-tone path.
            return [min_m]
        step_m = max(1e-9, step_mm / 1000.0)
        sizes: list[float] = []
        cur = min_m
        guard = 0
        while cur <= max_m + 1e-9 and guard < 10000:
            sizes.append(cur)
            cur += step_m
            guard += 1
        if not sizes:
            sizes = [min_m]
        return sizes

    @staticmethod
    def _size_for_tone(tone_darkness: float, allowed_sizes_m: list[float]) -> float:
        # tone_darkness: 0=white, 1=black
        if len(allowed_sizes_m) == 1:
            return allowed_sizes_m[0]
        idx = int(round(tone_darkness * (len(allowed_sizes_m) - 1)))
        idx = max(0, min(len(allowed_sizes_m) - 1, idx))
        return allowed_sizes_m[idx]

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
        if cfg.facade_w_m <= 0 or cfg.facade_h_m <= 0:
            raise ValueError("Facade width/height must be greater than 0.")
        if cfg.dpi <= 0:
            raise ValueError("DPI must be greater than 0.")
        if cfg.cell_size_m <= 0:
            raise ValueError("Cell size must be greater than 0.")

        w_px, h_px = facade_img.size
        cell_px = max(1, meters_to_pixels(cfg.cell_size_m, cfg.dpi))
        px_to_m_x = cfg.facade_w_m / float(w_px)
        px_to_m_y = cfg.facade_h_m / float(h_px)
        sampler = image_sampler or GrayImageSampler(facade_img)
        rows = max(1, (h_px + cell_px - 1) // cell_px)
        cols = max(1, (w_px + cell_px - 1) // cell_px)
        solid_threshold = self._clamp(float(cfg.solid_threshold), 0.0, 1.0)
        allowed_sizes_m = self._allowed_sizes_m(min_size_mm, max_size_mm, float(cfg.size_step_mm))

        for r in range(rows):
            if _cancel_requested(cancelled):
                raise OperationCancelled("Halftone generation canceled")
            y0 = r * cell_px
            y1 = min(h_px, y0 + cell_px)
            for c in range(cols):
                if _cancel_requested(cancelled) and c % 4 == 0:
                    raise OperationCancelled("Halftone generation canceled")
                x0 = c * cell_px
                x1 = min(w_px, x0 + cell_px)
                if x1 <= x0 or y1 <= y0:
                    continue
                g = sampler.mean(x0, y0, x1, y1)
                t_norm = gray_to_normalized(g)
                if solid_threshold < 1.0 and t_norm >= solid_threshold:
                    continue

                # Exact-tone via ordered dithering on darkness.
                tone = apply_tone_curve(t_norm, curve_type=cfg.curve_type, gamma=cfg.gamma)
                darkness = 1.0 - tone
                if darkness < self._ordered_threshold(r, c):
                    continue

                size_m = self._size_for_tone(darkness, allowed_sizes_m)
                if size_m <= 0.0:
                    continue

                cx_px = (x0 + x1) / 2.0
                cy_px = (y0 + y1) / 2.0
                cx_m = cx_px * px_to_m_x
                cy_m = cy_px * px_to_m_y
                half_m = size_m / 2.0
                for panel in panels:
                    if not panel.net_rect.contains_point(cx_m, cy_m):
                        continue
                    if cfg.edge_margin_m > 0.0:
                        if not self._inside_edge_margin(panel, cx_m, cy_m, half_m, cfg.edge_margin_m):
                            continue
                    st = self._choose_shape_type(g, cfg.shape_choice, cfg.shape_strategy)
                    panel.shapes.append(HalftoneShape(cx_m, cy_m, size_m, st))
                    break

        return HalftoneRunReport(
            strategy_id=self.strategy_id,
            candidate_count=sum(len(p.shapes) for p in panels),
        )


class HalftoneStrategyRegistry:
    def __init__(self) -> None:
        self._by_mode: dict[str, HalftoneStrategy] = {
            "Balanced": GridVariableSizeStrategy(),
            "Smooth Photo": SmoothPhotoStrategy(),
            "Exact Tone": ExactToneStrategy(),
        }

    def get(self, mode: str) -> HalftoneStrategy:
        return self._by_mode.get(mode, self._by_mode["Balanced"])


class ModeResolver:
    def resolve(self, cfg) -> ModeDecisionTrace:
        selected = str(getattr(cfg, "mode_selected", "Balanced") or "Balanced")
        if not bool(getattr(cfg, "feature_flags_enabled", False)):
            return ModeDecisionTrace(
                selected_mode=selected,
                effective_mode="Balanced",
                resolution="legacy",
                reason="feature_flags_disabled",
            )
        if not bool(getattr(cfg, "feature_flag_mode_system_v1", False)):
            return ModeDecisionTrace(
                selected_mode=selected,
                effective_mode="Balanced",
                resolution="legacy",
                reason="mode_system_flag_disabled",
            )
        return ModeDecisionTrace(
            selected_mode=selected,
            effective_mode=selected,
            resolution="manual",
            reason="mode_system_enabled",
        )
