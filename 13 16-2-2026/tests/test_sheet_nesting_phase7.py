from __future__ import annotations

from panels import PanelData, RectM
from app_ui.app.services.sheet_nesting import pack_panels_save_material


def _panel(w: float, h: float, row: int, col: int):
    return PanelData(
        row=row,
        col=col,
        gross_rect=RectM(0.0, 0.0, w, h),
        net_rect=RectM(0.0, 0.0, w, h),
        shapes=[],
    )


def test_save_material_pack_success():
    panels = [_panel(1.0, 0.5, 0, i) for i in range(4)]
    out = pack_panels_save_material(
        panels=panels,
        spacing_m=0.05,
        sheet_w_m=2.2,
        sheet_h_m=1.2,
        allow_rotate=True,
    )
    assert out.failed is False
    assert out.packed_count == 4
    assert len(out.placements) == 4
    assert 0.0 <= out.utilization_ratio <= 1.0


def test_save_material_pack_fail_small_sheet():
    panels = [_panel(1.0, 1.0, 0, i) for i in range(3)]
    out = pack_panels_save_material(
        panels=panels,
        spacing_m=0.05,
        sheet_w_m=1.2,
        sheet_h_m=1.2,
        allow_rotate=False,
    )
    assert out.failed is True

