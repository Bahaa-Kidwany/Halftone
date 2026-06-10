from __future__ import annotations

from app_ui.app.services.pipeline_service import build_3d_scene_data
from panels import HalftoneShape, PanelData, RectM


def _panel_with_shape(shape_type: str) -> PanelData:
    gross = RectM(0.0, 0.0, 1.0, 1.0)
    net = RectM(0.1, 0.1, 0.8, 0.8)
    return PanelData(
        row=0,
        col=0,
        gross_rect=gross,
        net_rect=net,
        shapes=[HalftoneShape(0.5, 0.5, 0.02, shape_type)],
        mount_features=[],
        mount_mark=None,
    )


def test_build_3d_scene_data_maps_hexagon_shape_id():
    scene = build_3d_scene_data([_panel_with_shape("hexagon")], thickness_m=0.002, spacing_m=0.0)
    assert scene.total_holes == 1
    assert scene.hole_instances[0][4] == 4.0


def test_build_3d_scene_data_maps_star_shape_id():
    scene = build_3d_scene_data([_panel_with_shape("star")], thickness_m=0.002, spacing_m=0.0)
    assert scene.total_holes == 1
    assert scene.hole_instances[0][4] == 5.0
