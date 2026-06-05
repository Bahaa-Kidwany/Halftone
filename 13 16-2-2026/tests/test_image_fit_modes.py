from __future__ import annotations

from pathlib import Path

from PIL import Image


def _make_source_image(path: Path) -> None:
    img = Image.new("L", (4, 2))
    values = [0, 80, 160, 240]
    for y in range(2):
        for x, value in enumerate(values):
            img.putpixel((x, y), value)
    img.save(path)


def test_stretch_and_crop_fit_modes(tmp_path):
    from image_processing import load_and_fit_image_to_facade

    src = tmp_path / "source.png"
    _make_source_image(src)

    stretch = load_and_fit_image_to_facade(
        str(src),
        facade_w_m=0.1,
        facade_h_m=0.1,
        dpi=10,
        fit_mode="Stretch/Squeeze",
    )
    crop = load_and_fit_image_to_facade(
        str(src),
        facade_w_m=0.1,
        facade_h_m=0.1,
        dpi=10,
        fit_mode="Crop",
    )

    assert stretch.size == crop.size == (39, 39)
    assert stretch.getpixel((0, 19)) < 20
    assert stretch.getpixel((38, 19)) > 220
    assert crop.getpixel((0, 19)) > 20
    assert crop.getpixel((38, 19)) < 220
    assert crop.getpixel((0, 19)) > stretch.getpixel((0, 19)) + 10
    assert crop.getpixel((38, 19)) < stretch.getpixel((38, 19)) - 10


def test_panel_grid_scales_with_final_footprint(mock_app):
    from app_ui.app.services.pipeline_service import (
        build_panels_geometry_only_from_config,
        collect_pipeline_config,
    )

    mock_app.facade_w_edit.setText("2.2")
    mock_app.facade_h_edit.setText("2.1")

    cfg = collect_pipeline_config(mock_app)
    panels, grid = build_panels_geometry_only_from_config(cfg)

    assert grid.cols == 2
    assert grid.rows == 1
    assert len(panels) == 2
