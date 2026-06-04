from __future__ import annotations

from PIL import Image, ImageDraw

from app_ui.app.services.auto_settings import recommend_auto_halftone_settings


def test_auto_settings_are_valid_for_plain_image(tmp_path):
    path = tmp_path / "plain.png"
    Image.new("RGB", (300, 180), (210, 210, 210)).save(path)

    settings = recommend_auto_halftone_settings(str(path), 2.0, 1.2)

    assert settings.facade_w_m == 2.0
    assert settings.facade_h_m == 1.2
    assert 12.0 <= settings.cell_size_mm <= 42.0
    assert 0.0 <= settings.min_size_mm <= settings.max_size_mm
    assert settings.max_size_mm < settings.cell_size_mm
    assert settings.mode_selected in {"Balanced", "Smooth Photo", "Exact Tone"}
    assert settings.mode_auto_select is True
    assert settings.safety_enabled is True


def test_detailed_image_gets_finer_cells_than_plain_image(tmp_path):
    plain_path = tmp_path / "plain.png"
    detailed_path = tmp_path / "detailed.png"
    Image.new("RGB", (400, 400), (190, 190, 190)).save(plain_path)

    detailed = Image.new("RGB", (400, 400), (245, 245, 245))
    draw = ImageDraw.Draw(detailed)
    for x in range(0, 400, 12):
        draw.line((x, 0, 399 - x, 399), fill=(20, 20, 20), width=3)
    for y in range(0, 400, 20):
        draw.line((0, y, 399, y), fill=(80, 80, 80), width=2)
    detailed.save(detailed_path)

    plain = recommend_auto_halftone_settings(str(plain_path), 3.0, 3.0)
    detailed_settings = recommend_auto_halftone_settings(str(detailed_path), 3.0, 3.0)

    assert detailed_settings.cell_size_mm <= plain.cell_size_mm
