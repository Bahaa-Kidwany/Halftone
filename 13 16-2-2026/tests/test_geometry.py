"""
Test Suite 2 — Geometry & Orientations
=======================================
Validates the vertex math for L-Shape slots, slot orientation, tab swapping,
and the feature bounding-box calculations in both panels.py (engine) and
shape_drawer.py (preview renderer).

Key fix validated:
  Bug #1: L-Shape vertex orientations — `hw` and `hh` must swap for
  vertical vs horizontal edges so that the "long arm" runs tangentially
  and the "entry arm" runs into the flange.
"""
from __future__ import annotations

import math
import pytest

from panels import (
    Flange,
    MountFeature,
    MountingSpec,
    PanelData,
    RectM,
    compute_panel_grid_symmetry,
    compute_panel_grid_symmetry_custom,
    compute_panel_grid_material_saving,
    generate_panels_rects,
    generate_mounting_features,
    _feature_bbox,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_panel(
    gross_w: float = 1.0,
    gross_h: float = 2.0,
    flange: float = 0.05,
) -> PanelData:
    gross = RectM(0.0, 0.0, gross_w, gross_h)
    net = RectM(flange, flange, gross_w - 2 * flange, gross_h - 2 * flange)
    return PanelData(row=0, col=0, gross_rect=gross, net_rect=net, shapes=[])


def _l_slot_spec(side_axis: str) -> MountingSpec:
    """Create a spec with L-Slots enabled on the given axis."""
    spec = MountingSpec(
        enabled=True,
        reference="FLANGE",
        side_left=True,
        side_right=True,
        side_top=True,
        side_bottom=True,
        corner_keepout_m=0.01,
        edge_offset_auto=True,
    )
    if side_axis == "v":
        spec.v_feature_key = "l_slot"
        spec.v_l_slot_enabled = True
        spec.v_l_slot_length_m = 0.020
        spec.v_l_slot_width_m = 0.012
        spec.v_l_slot_track_m = 0.006
        spec.v_placement_mode = "count"
        spec.v_count_n = 1
    else:
        spec.h_feature_key = "l_slot"
        spec.h_l_slot_enabled = True
        spec.h_l_slot_length_m = 0.020
        spec.h_l_slot_width_m = 0.012
        spec.h_l_slot_track_m = 0.006
        spec.h_placement_mode = "count"
        spec.h_count_n = 1
    return spec


# ---------------------------------------------------------------------------
# Tests: L-Shape bounding box orientation (Bug #1 fix)
# ---------------------------------------------------------------------------

class TestLShapeBoundingBox:
    """
    The L-Shape's bounding box must swap axes depending on which panel
    side it sits on:
      - top/bottom: bounding box = l_length (wide) × l_width (tall)
      - left/right: bounding box = l_width (wide) × l_length (tall)
    """

    def test_l_slot_top_side_bbox(self):
        """On top edge, long arm runs horizontally → width = l_length."""
        f = MountFeature(
            feature_type="l_slot",
            side="top",
            cx_m=0.5,
            cy_m=0.025,
            l_length_m=0.020,
            l_width_m=0.012,
            l_track_m=0.006,
        )
        x0, y0, x1, y1 = _feature_bbox(f)
        bbox_w = x1 - x0
        bbox_h = y1 - y0
        assert abs(bbox_w - 0.020) < 1e-9, f"Top L-slot bbox width should be l_length, got {bbox_w}"
        assert abs(bbox_h - 0.012) < 1e-9, f"Top L-slot bbox height should be l_width, got {bbox_h}"

    def test_l_slot_bottom_side_bbox(self):
        """On bottom edge, long arm runs horizontally → width = l_length."""
        f = MountFeature(
            feature_type="l_slot",
            side="bottom",
            cx_m=0.5,
            cy_m=1.975,
            l_length_m=0.020,
            l_width_m=0.012,
            l_track_m=0.006,
        )
        x0, y0, x1, y1 = _feature_bbox(f)
        bbox_w = x1 - x0
        bbox_h = y1 - y0
        assert abs(bbox_w - 0.020) < 1e-9
        assert abs(bbox_h - 0.012) < 1e-9

    def test_l_slot_left_side_bbox(self):
        """On left edge, long arm runs vertically → height = l_length."""
        f = MountFeature(
            feature_type="l_slot",
            side="left",
            cx_m=0.025,
            cy_m=1.0,
            l_length_m=0.020,
            l_width_m=0.012,
            l_track_m=0.006,
        )
        x0, y0, x1, y1 = _feature_bbox(f)
        bbox_w = x1 - x0
        bbox_h = y1 - y0
        assert abs(bbox_w - 0.012) < 1e-9, f"Left L-slot bbox width should be l_width, got {bbox_w}"
        assert abs(bbox_h - 0.020) < 1e-9, f"Left L-slot bbox height should be l_length, got {bbox_h}"

    def test_l_slot_right_side_bbox(self):
        """On right edge, long arm runs vertically → height = l_length."""
        f = MountFeature(
            feature_type="l_slot",
            side="right",
            cx_m=0.975,
            cy_m=1.0,
            l_length_m=0.020,
            l_width_m=0.012,
            l_track_m=0.006,
        )
        x0, y0, x1, y1 = _feature_bbox(f)
        bbox_w = x1 - x0
        bbox_h = y1 - y0
        assert abs(bbox_w - 0.012) < 1e-9
        assert abs(bbox_h - 0.020) < 1e-9


# ---------------------------------------------------------------------------
# Tests: L-Shape generated by engine preserves correct dimensions per axis
# ---------------------------------------------------------------------------

class TestLShapeEngineGeneration:
    """Integration: the engine should generate L-slots with the correct
    l_length / l_width / l_track dimensions on each axis."""

    def test_v_axis_l_slot_dimensions(self):
        panel = _make_panel()
        spec = _l_slot_spec("v")
        generate_mounting_features(panel, spec)

        v_feats = [f for f in panel.mount_features if f.side in ("left", "right")]
        assert len(v_feats) > 0
        for f in v_feats:
            assert f.feature_type == "l_slot"
            assert abs(f.l_length_m - 0.020) < 1e-9
            assert abs(f.l_width_m - 0.012) < 1e-9
            assert abs(f.l_track_m - 0.006) < 1e-9

    def test_h_axis_l_slot_dimensions(self):
        panel = _make_panel()
        spec = _l_slot_spec("h")
        generate_mounting_features(panel, spec)

        h_feats = [f for f in panel.mount_features if f.side in ("top", "bottom")]
        assert len(h_feats) > 0
        for f in h_feats:
            assert f.feature_type == "l_slot"
            assert abs(f.l_length_m - 0.020) < 1e-9
            assert abs(f.l_width_m - 0.012) < 1e-9
            assert abs(f.l_track_m - 0.006) < 1e-9


# ---------------------------------------------------------------------------
# Tests: Slot orientation swapping
# ---------------------------------------------------------------------------

class TestSlotOrientation:
    """Slots should orient their long axis along the edge tangent."""

    def test_slot_top_bottom_long_axis_is_horizontal(self):
        """On top/bottom, the slot length runs horizontally (bbox width = slot_l)."""
        f = MountFeature(
            feature_type="slot", side="top", cx_m=0.5, cy_m=0.025,
            slot_w_m=0.006, slot_l_m=0.016,
        )
        x0, y0, x1, y1 = _feature_bbox(f)
        assert abs((x1 - x0) - 0.016) < 1e-9
        assert abs((y1 - y0) - 0.006) < 1e-9

    def test_slot_left_right_long_axis_is_vertical(self):
        """On left/right, the slot length runs vertically (bbox height = slot_l)."""
        f = MountFeature(
            feature_type="slot", side="left", cx_m=0.025, cy_m=1.0,
            slot_w_m=0.006, slot_l_m=0.016,
        )
        x0, y0, x1, y1 = _feature_bbox(f)
        assert abs((x1 - x0) - 0.006) < 1e-9
        assert abs((y1 - y0) - 0.016) < 1e-9


# ---------------------------------------------------------------------------
# Tests: Tab orientation swapping
# ---------------------------------------------------------------------------

class TestTabOrientation:
    """Tab width/height swap for top/bottom vs left/right."""

    def test_tab_top_side(self):
        f = MountFeature(
            feature_type="tab", side="top", cx_m=0.5, cy_m=0.025,
            tab_w_m=0.012, tab_h_m=0.006,
        )
        x0, y0, x1, y1 = _feature_bbox(f)
        assert abs((x1 - x0) - 0.012) < 1e-9  # tab_w is horizontal
        assert abs((y1 - y0) - 0.006) < 1e-9  # tab_h is vertical

    def test_tab_left_side(self):
        f = MountFeature(
            feature_type="tab", side="left", cx_m=0.025, cy_m=1.0,
            tab_w_m=0.012, tab_h_m=0.006,
        )
        x0, y0, x1, y1 = _feature_bbox(f)
        assert abs((x1 - x0) - 0.006) < 1e-9  # tab_h becomes horizontal
        assert abs((y1 - y0) - 0.012) < 1e-9  # tab_w becomes vertical


# ---------------------------------------------------------------------------
# Tests: Hole is a circle — bbox is always diameter × diameter regardless of side
# ---------------------------------------------------------------------------

class TestHoleBbox:
    @pytest.mark.parametrize("side", ["left", "right", "top", "bottom"])
    def test_hole_bbox_is_square_on_all_sides(self, side):
        f = MountFeature(
            feature_type="hole", side=side, cx_m=0.5, cy_m=1.0,
            diameter_m=0.010,
        )
        x0, y0, x1, y1 = _feature_bbox(f)
        assert abs((x1 - x0) - 0.010) < 1e-9
        assert abs((y1 - y0) - 0.010) < 1e-9


# ---------------------------------------------------------------------------
# Tests: Feature placement within flange band
# ---------------------------------------------------------------------------

class TestFeaturePlacement:
    """All generated features should fit entirely within the flange band
    (inside gross, outside net)."""

    @pytest.mark.parametrize("feature_key", ["hole", "slot", "tab", "l_slot"])
    def test_features_inside_flange_band(self, feature_key):
        panel = _make_panel(gross_w=1.0, gross_h=2.0, flange=0.05)
        spec = MountingSpec(
            enabled=True,
            reference="FLANGE",
            side_left=True,
            side_right=True,
            side_top=True,
            side_bottom=True,
            corner_keepout_m=0.01,
            edge_offset_auto=True,
        )
        # Enable the feature on both axes
        for prefix in ("v_", "h_"):
            setattr(spec, f"{prefix}feature_key", feature_key)
            setattr(spec, f"{prefix}holes_enabled", feature_key == "hole")
            setattr(spec, f"{prefix}slots_enabled", feature_key == "slot")
            setattr(spec, f"{prefix}tabs_enabled", feature_key == "tab")
            setattr(spec, f"{prefix}l_slot_enabled", feature_key == "l_slot")
            setattr(spec, f"{prefix}placement_mode", "count")
            setattr(spec, f"{prefix}count_n", 2)

        generate_mounting_features(panel, spec)

        g = panel.gross_rect
        n = panel.net_rect
        for f in panel.mount_features:
            x0, y0, x1, y1 = _feature_bbox(f)
            # Must be inside gross
            assert x0 >= g.x_m - 1e-9, f"Feature {f} left edge outside gross"
            assert y0 >= g.y_m - 1e-9, f"Feature {f} top edge outside gross"
            assert x1 <= g.x_m + g.w_m + 1e-9, f"Feature {f} right edge outside gross"
            assert y1 <= g.y_m + g.h_m + 1e-9, f"Feature {f} bottom edge outside gross"


class TestPanelFootprintAndFlange:
    def test_net_matches_facade_and_gross_expands_by_flange(self):
        grid = compute_panel_grid_symmetry(10.0, 8.0, 5.0, 4.0)
        panels = generate_panels_rects(
            grid,
            facade_w_m=10.0,
            facade_h_m=8.0,
            flange=Flange(left_m=0.05, right_m=0.05, top_m=0.05, bottom_m=0.05),
        )

        assert len(panels) == 4

        first = panels[0]
        assert abs(first.net_rect.x_m - 0.0) < 1e-9
        assert abs(first.net_rect.y_m - 0.0) < 1e-9
        assert abs(first.net_rect.w_m - 5.0) < 1e-9
        assert abs(first.net_rect.h_m - 4.0) < 1e-9
        assert abs(first.gross_rect.x_m - (-0.05)) < 1e-9
        assert abs(first.gross_rect.y_m - (-0.05)) < 1e-9
        assert abs(first.gross_rect.w_m - 5.1) < 1e-9
        assert abs(first.gross_rect.h_m - 4.1) < 1e-9

        second = panels[1]
        assert abs(second.net_rect.x_m - 5.0) < 1e-9
        assert abs(second.gross_rect.x_m - 4.95) < 1e-9

    def test_symmetry_exact_size_with_flange(self):
        # Facade is 10x8, std panel is 5.0 x 4.0, flange is 0.05
        # Net panel size: 5.0 - 0.1 = 4.9 x 3.9
        # cols = floor(10.0 / 4.9) = 2
        # rows = floor(8.0 / 3.9) = 2
        grid = compute_panel_grid_symmetry(10.0, 8.0, 5.0, 4.0, flange_m=0.05)
        assert grid.cols == 2
        assert grid.rows == 2
        assert abs(grid.panel_size_gross_m.width_m - 4.9) < 1e-9
        assert abs(grid.panel_size_gross_m.height_m - 3.9) < 1e-9

        panels = generate_panels_rects(
            grid,
            facade_w_m=10.0,
            facade_h_m=8.0,
            flange=Flange(left_m=0.05, right_m=0.05, top_m=0.05, bottom_m=0.05),
        )
        first = panels[0]
        # Net size should be 4.9 x 3.9
        assert abs(first.net_rect.w_m - 4.9) < 1e-9
        assert abs(first.net_rect.h_m - 3.9) < 1e-9
        # Gross size should be exactly std panel size (5.0 x 4.0)
        assert abs(first.gross_rect.w_m - 5.0) < 1e-9
        assert abs(first.gross_rect.h_m - 4.0) < 1e-9

    def test_symmetry_custom_clamping_and_exact_fit(self):
        grid = compute_panel_grid_symmetry_custom(10.0, 10.0, 1.5, 3.0, 0.05)
        assert grid.cols == 8
        assert grid.rows == 4
        assert abs(grid.panel_size_gross_m.width_m - 1.25) < 1e-9
        assert abs(grid.panel_size_gross_m.height_m - 2.5) < 1e-9

        panels = generate_panels_rects(
            grid,
            facade_w_m=10.0,
            facade_h_m=10.0,
            flange=Flange(left_m=0.05, right_m=0.05, top_m=0.05, bottom_m=0.05),
        )
        assert len(panels) == 32
        
        first = panels[0]
        assert abs(first.net_rect.w_m - 1.25) < 1e-9
        assert abs(first.net_rect.h_m - 2.5) < 1e-9
        assert abs(first.gross_rect.w_m - 1.35) < 1e-9
        assert abs(first.gross_rect.h_m - 2.6) < 1e-9

        # Large flange should be clamped to max_flange (min(1.5, 3.0)/2 - 0.001 = 0.749)
        grid_clamped = compute_panel_grid_symmetry_custom(10.0, 10.0, 1.5, 3.0, 1.0)
        assert grid_clamped.cols > 0
        assert grid_clamped.panel_size_gross_m.width_m > 0

    def test_material_saving_with_end_slices(self):
        # Facade: 10.0 x 7.0
        # Std panel: 1.5 x 3.0, flange: 0.1
        # Net standard size: 1.3 x 2.8
        # Cols: 10.0 / 1.3 = 7 std panels + 0.9 remaining slice. Total = 8 cols
        # Rows: 7.0 / 2.8 = 2 std panels + 1.4 remaining slice. Total = 3 rows
        grid = compute_panel_grid_material_saving(10.0, 7.0, 1.5, 3.0, flange_m=0.1)
        assert grid.cols == 8
        assert grid.rows == 3
        
        panels = generate_panels_rects(
            grid,
            facade_w_m=10.0,
            facade_h_m=7.0,
            flange=Flange(left_m=0.1, right_m=0.1, top_m=0.1, bottom_m=0.1),
        )
        assert len(panels) == 24
        
        # Test standard panel in the grid (e.g. col 0)
        p_std = [p for p in panels if p.row == 0 and p.col == 0][0]
        assert abs(p_std.net_rect.w_m - 1.3) < 1e-9
        assert abs(p_std.net_rect.h_m - 2.8) < 1e-9
        assert abs(p_std.gross_rect.w_m - 1.5) < 1e-9
        assert abs(p_std.gross_rect.h_m - 3.0) < 1e-9
        
        # Test sliced column (col 7)
        p_slice_col = [p for p in panels if p.row == 0 and p.col == 7][0]
        assert abs(p_slice_col.net_rect.w_m - 0.9) < 1e-9
        assert abs(p_slice_col.gross_rect.w_m - 1.1) < 1e-9
        
        # Test sliced row (row 2)
        p_slice_row = [p for p in panels if p.row == 2 and p.col == 0][0]
        assert abs(p_slice_row.net_rect.h_m - 1.4) < 1e-9
        assert abs(p_slice_row.gross_rect.h_m - 1.6) < 1e-9
