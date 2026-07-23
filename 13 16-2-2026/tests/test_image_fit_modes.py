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

    stretch, stretch_info = load_and_fit_image_to_facade(
        str(src),
        facade_w_m=0.1,
        facade_h_m=0.1,
        dpi=10,
        fit_mode="Stretch/Squeeze",
    )
    crop, crop_info = load_and_fit_image_to_facade(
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
    assert stretch_info.source_pixels == crop_info.source_pixels == 8
    assert stretch_info.capped is False
    assert crop_info.capped is False


def test_preview_pixel_budget_reports_without_downscaling(tmp_path):
    from image_processing import DEFAULT_PREVIEW_MAX_PIXELS, load_and_fit_image_to_facade

    src = tmp_path / "source.png"
    _make_source_image(src)

    preview, info = load_and_fit_image_to_facade(
        str(src),
        facade_w_m=0.1,
        facade_h_m=0.1,
        dpi=10,
        fit_mode="Stretch/Squeeze",
        max_pixels=DEFAULT_PREVIEW_MAX_PIXELS,
    )

    assert preview.size == (39, 39)
    assert info.capped is False
    assert info.pixel_budget == DEFAULT_PREVIEW_MAX_PIXELS
    assert info.fitted_pixels == preview.size[0] * preview.size[1]


def test_compose_image_in_footprint_clips_and_fills_white():
    from image_processing import compose_image_in_footprint

    source = Image.new("RGB", (2, 2), (200, 10, 20))
    result = compose_image_in_footprint(
        source,
        output_size=(6, 4),
        destination_rect=(-2, 1, 4, 2),
    )

    assert result.size == (6, 4)
    assert result.getpixel((0, 1)) == (200, 10, 20)
    assert result.getpixel((1, 2)) == (200, 10, 20)
    assert result.getpixel((2, 1)) == (255, 255, 255)
    assert result.getpixel((5, 3)) == (255, 255, 255)


def test_compose_image_in_footprint_stretches_axes_independently():
    from image_processing import compose_image_in_footprint

    source = Image.new("RGB", (2, 1))
    source.putpixel((0, 0), (0, 0, 0))
    source.putpixel((1, 0), (255, 255, 255))

    result = compose_image_in_footprint(
        source,
        output_size=(8, 6),
        destination_rect=(1, 2, 6, 2),
    )

    assert result.size == (8, 6)
    assert result.getpixel((0, 2)) == (255, 255, 255)
    assert result.getpixel((1, 2))[0] < 30
    assert result.getpixel((6, 2))[0] > 225
    assert result.getpixel((7, 2)) == (255, 255, 255)
    assert result.getpixel((3, 1)) == (255, 255, 255)
    assert result.getpixel((3, 4)) == (255, 255, 255)


def test_pipeline_reuses_prepared_crop_image_without_disk_reload(tmp_path):
    from app_ui.app.services.pipeline_service import _load_facade_image_for_pipeline
    from app_ui.app.contracts import PipelineConfig
    from image_processing import meters_to_pixels
    from panels import MountingSpec

    prepared_path = tmp_path / "prepared.png"
    prepared_path.write_bytes(b"placeholder")

    class _App:
        pass

    app = _App()
    app._preview_facade_image_cache_key = None
    app._preview_facade_image_cache_image = None
    app._preview_facade_image_cache_info = None
    app._preview_facade_image_cache_sampler = None
    app._prepared_crop_image_cache_path = str(prepared_path)

    width_m = 0.1
    height_m = 0.1
    dpi = 10
    prepared_gray = Image.new(
        "L",
        (meters_to_pixels(width_m, dpi), meters_to_pixels(height_m, dpi)),
        127,
    )
    app._prepared_crop_image_cache_gray = prepared_gray

    cfg = PipelineConfig(
        img_path=str(prepared_path),
        facade_w_m=width_m,
        facade_h_m=height_m,
        dpi=dpi,
        offset_x_m=0.0,
        offset_y_m=0.0,
        image_fit_mode="Stretch/Squeeze",
        panel_mode="Symmetry",
        std_w=1.0,
        std_h=2.0,
        flange_all=0.0,
        mount_spec=MountingSpec(),
        cell_size_m=0.025,
        min_size_mm=3.0,
        max_size_mm=20.0,
        dark_big=True,
        shape_choice="circle",
        stock_type="Off",
        curve_type="gamma",
        gamma=1.5,
        grid_mode="square",
        shape_strategy="single",
        edge_margin_m=0.01,
        size_step_mm=0.0,
        solid_threshold=1.0,
        fast_preview=False,
        spacing_m=0.1,
        panel_thickness_m=0.002,
        view_mode="Facade",
        render_mode="Normal",
    )

    image, info, sampler, cache_hit, _elapsed_ms = _load_facade_image_for_pipeline(
        app,
        cfg,
        preview_mode=True,
    )

    assert image is prepared_gray
    assert info.fitted_pixels == prepared_gray.size[0] * prepared_gray.size[1]
    assert sampler.array.shape == (prepared_gray.size[1], prepared_gray.size[0])
    assert cache_hit is False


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


def test_large_image_fitted_pixels_are_capped(tmp_path):
    # Test that load_and_fit_image_to_facade downscales the image and caps fitted pixels
    # when the facade footprint exceeds the pixel budget.
    from image_processing import load_and_fit_image_to_facade
    
    src = tmp_path / "large_source.png"
    # Create a source image of size 100x100. Every step has comments.
    Image.new("L", (100, 100), 127).save(src)
    
    # Run with facade dimensions and high DPI so that expected fitted footprint is 200x200 = 40,000 pixels.
    # Set max_pixels budget to 5000 pixels.
    fitted_img, info = load_and_fit_image_to_facade(
        str(src),
        facade_w_m=0.2,
        facade_h_m=0.2,
        dpi=25400,  # Ensure it exceeds the budget of 5000
        fit_mode="Stretch/Squeeze",
        max_pixels=5000,
    )
    
    # Assert that the image was capped and downscaled under 5000 pixels.
    assert info.capped is True
    assert info.fitted_pixels <= 5000
    assert fitted_img.size == (info.fitted_width_px, info.fitted_height_px)
