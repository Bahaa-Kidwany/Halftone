from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageFilter, ImageOps


@dataclass(slots=True)
class AutoHalftoneSettings:
    facade_w_m: float
    facade_h_m: float
    dpi: float
    panel_mode: str
    std_panel: str
    custom_panel_w_m: float
    custom_panel_h_m: float
    panel_thickness_mm: float
    flange_mm: float
    cell_size_mm: float
    min_size_mm: float
    max_size_mm: float
    shape: str
    dark_big: bool
    stock: str
    curve_type: str
    gamma: float
    grid_mode: str
    shape_strategy: str
    solid_threshold: float
    edge_margin_mm: float
    size_step: str
    size_step_custom_mm: float
    mode_selected: str
    mode_auto_select: bool
    mode_lock: bool
    safety_enabled: bool
    safety_policy: str
    safety_min_web_mm: float
    safety_mount_keepout_mm: float
    safety_max_open_ratio: float
    safety_kerf_mm: float
    notes: list[str] = field(default_factory=list)


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _round_to(value: float, step: float) -> float:
    if step <= 0:
        return value
    return round(value / step) * step


def _image_metrics_from_image(img: Image.Image) -> dict[str, float]:
    img = ImageOps.exif_transpose(img).convert("L")
    img.thumbnail((512, 512), Image.Resampling.LANCZOS)
    arr = np.asarray(img, dtype=np.float32) / 255.0
    if arr.size == 0:
        raise ValueError("Image is empty.")

    p05, p95 = np.percentile(arr, [5, 95])
    contrast = float(max(0.0, p95 - p05))
    std = float(np.std(arr))
    mean = float(np.mean(arr))

    edges = np.asarray(img.filter(ImageFilter.FIND_EDGES), dtype=np.float32) / 255.0
    edge_density = float(np.mean(edges > 0.18))
    detail_score = _clamp((contrast * 0.55) + (std * 0.75) + (edge_density * 0.65), 0.0, 1.0)

    hist, _ = np.histogram(arr, bins=32, range=(0.0, 1.0), density=False)
    probs = hist.astype(np.float64) / max(1, int(hist.sum()))
    probs = probs[probs > 0]
    entropy = float(-np.sum(probs * np.log2(probs)) / 5.0)

    return {
        "mean": mean,
        "contrast": contrast,
        "std": std,
        "edge_density": edge_density,
        "detail_score": detail_score,
        "entropy": entropy,
    }


def _image_metrics(image_path: str) -> dict[str, float]:
    with Image.open(image_path) as img:
        return _image_metrics_from_image(img)


def recommend_auto_halftone_settings_from_image(
    image: Image.Image,
    facade_w_m: float,
    facade_h_m: float,
) -> AutoHalftoneSettings:
    facade_w_m = max(0.001, float(facade_w_m))
    facade_h_m = max(0.001, float(facade_h_m))
    metrics = _image_metrics_from_image(image)

    short_mm = min(facade_w_m, facade_h_m) * 1000.0
    long_mm = max(facade_w_m, facade_h_m) * 1000.0
    detail = metrics["detail_score"]
    contrast = metrics["contrast"]
    edge_density = metrics["edge_density"]
    entropy = metrics["entropy"]

    target_short_cells = 75.0 + detail * 80.0 + entropy * 22.0
    if long_mm / max(1.0, short_mm) > 2.2:
        target_short_cells *= 0.92
    cell_size_mm = _round_to(short_mm / max(45.0, target_short_cells), 1.0)
    cell_size_mm = _clamp(cell_size_mm, 12.0, 42.0)

    max_open_ratio = 0.76 if detail >= 0.42 else 0.70
    max_size_mm = _round_to(cell_size_mm * max_open_ratio, 0.5)
    min_size_mm = _round_to(max(2.5, cell_size_mm * (0.12 + (0.06 * (1.0 - contrast)))), 0.5)
    min_size_mm = min(min_size_mm, max_size_mm * 0.45)

    if detail >= 0.55:
        mode = "Balanced"
        grid_mode = "staggered"
        curve_type = "s_curve"
        gamma = 1.25
        shape_strategy = "single"
        shape = "Circle"
        notes = ["high detail image: balanced mode with staggered grid"]
    elif contrast >= 0.58 and edge_density < 0.24:
        mode = "Balanced"
        grid_mode = "square"
        curve_type = "gamma"
        gamma = 1.15
        shape_strategy = "single"
        shape = "Circle"
        notes = ["strong graphic contrast: balanced mode with tighter tonal curve"]
    else:
        mode = "Balanced"
        grid_mode = "square"
        curve_type = "gamma"
        gamma = 1.35
        shape_strategy = "single"
        shape = "Circle"
        notes = ["moderate detail image: balanced mode"]

    if metrics["mean"] > 0.68:
        gamma = max(1.05, gamma - 0.15)
        notes.append("bright image: lighter gamma")
    elif metrics["mean"] < 0.32:
        gamma = min(1.8, gamma + 0.2)
        notes.append("dark image: stronger gamma")

    facade_area = facade_w_m * facade_h_m
    if facade_area <= 6.0:
        std_panel = "1 x 2"
    elif facade_area <= 18.0:
        std_panel = "1.25 x 2.5"
    else:
        std_panel = "1.5 x 3"

    panel_thickness_mm = 2.0 if facade_area <= 18.0 else 3.0
    flange_mm = _clamp(_round_to(cell_size_mm * 2.0, 5.0), 35.0, 75.0)
    edge_margin_mm = max(8.0, _round_to(cell_size_mm * 0.45, 1.0))
    safety_min_web_mm = max(1.5, _round_to(cell_size_mm * 0.12, 0.5))

    return AutoHalftoneSettings(
        facade_w_m=facade_w_m,
        facade_h_m=facade_h_m,
        dpi=30.0,
        panel_mode="Symmetry",
        std_panel=std_panel,
        custom_panel_w_m=1.0,
        custom_panel_h_m=2.0,
        panel_thickness_mm=panel_thickness_mm,
        flange_mm=flange_mm,
        cell_size_mm=cell_size_mm,
        min_size_mm=min_size_mm,
        max_size_mm=max_size_mm,
        shape=shape,
        dark_big=True,
        stock="Off",
        curve_type=curve_type,
        gamma=gamma,
        grid_mode=grid_mode,
        shape_strategy=shape_strategy,
        solid_threshold=1.0,
        edge_margin_mm=edge_margin_mm,
        size_step="Free",
        size_step_custom_mm=0.5,
        mode_selected=mode,
        mode_auto_select=False,
        mode_lock=False,
        safety_enabled=True,
        safety_policy="Warn",
        safety_min_web_mm=safety_min_web_mm,
        safety_mount_keepout_mm=max(0.0, edge_margin_mm),
        safety_max_open_ratio=0.62,
        safety_kerf_mm=0.0,
        notes=notes,
    )


def recommend_auto_halftone_settings(
    image_path: str,
    facade_w_m: float,
    facade_h_m: float,
) -> AutoHalftoneSettings:
    with Image.open(image_path) as img:
        return recommend_auto_halftone_settings_from_image(img, facade_w_m, facade_h_m)
