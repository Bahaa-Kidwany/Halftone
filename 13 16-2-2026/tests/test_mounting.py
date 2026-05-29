"""
Test Suite 1 — Dual-Axis Mounting Logic
========================================
Validates that v_* (Vertical / Left-Right) and h_* (Horizontal / Top-Bottom)
parameters are correctly isolated and dispatched to the right panel edges.

Covers:
  - Single-axis-only configurations (V only, H only)
  - Mixed dual-axis configurations (different feature types per axis)
  - "None" on one axis produces zero features on that axis's edges
  - Pitch vs Count placement modes per axis
  - Edge clearances and corner keepout apply correctly
  - Side enable/disable filters correctly
"""
from __future__ import annotations

import pytest

from panels import (
    Flange,
    MountingSpec,
    PanelData,
    PanelGrid,
    RectM,
    generate_mounting_features,
    generate_panels_rects,
)
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from conftest import FakeCheckBox, FakeComboBox, FakeLineEdit


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_panel(
    gross_w: float = 1.0,
    gross_h: float = 2.0,
    flange: float = 0.05,
    row: int = 0,
    col: int = 0,
) -> PanelData:
    """Create a single PanelData with uniform flange on all sides."""
    gross = RectM(x_m=0.0, y_m=0.0, w_m=gross_w, h_m=gross_h)
    net = RectM(
        x_m=flange,
        y_m=flange,
        w_m=max(0.0, gross_w - 2 * flange),
        h_m=max(0.0, gross_h - 2 * flange),
    )
    return PanelData(row=row, col=col, gross_rect=gross, net_rect=net, shapes=[])


def _make_dual_spec(
    v_feature: str = "none",
    h_feature: str = "none",
    v_pitch_m: float = 0.30,
    h_pitch_m: float = 0.30,
    v_count: int = 4,
    h_count: int = 4,
    v_mode: str = "pitch",
    h_mode: str = "pitch",
    corner_keepout_m: float = 0.03,
) -> MountingSpec:
    """Build a MountingSpec with dual-axis settings."""
    spec = MountingSpec(
        enabled=True,
        reference="FLANGE",
        side_left=True,
        side_right=True,
        side_top=True,
        side_bottom=True,
        corner_keepout_m=corner_keepout_m,
        edge_offset_auto=True,
    )
    # Vertical axis
    spec.v_feature_key = v_feature
    spec.v_holes_enabled = v_feature == "hole"
    spec.v_slots_enabled = v_feature == "slot"
    spec.v_tabs_enabled = v_feature == "tab"
    spec.v_l_slot_enabled = v_feature == "l_slot"
    spec.v_placement_mode = v_mode
    spec.v_pitch_m = v_pitch_m
    spec.v_count_n = v_count

    # Horizontal axis
    spec.h_feature_key = h_feature
    spec.h_holes_enabled = h_feature == "hole"
    spec.h_slots_enabled = h_feature == "slot"
    spec.h_tabs_enabled = h_feature == "tab"
    spec.h_l_slot_enabled = h_feature == "l_slot"
    spec.h_placement_mode = h_mode
    spec.h_pitch_m = h_pitch_m
    spec.h_count_n = h_count

    return spec


# ---------------------------------------------------------------------------
# Tests: Axis isolation
# ---------------------------------------------------------------------------

class TestAxisIsolation:
    """Ensure that V and H parameters are routed to the correct edges."""

    def test_v_only_hole_no_h_features(self):
        """V-axis = Hole, H-axis = None → features only on left/right."""
        panel = _make_panel()
        spec = _make_dual_spec(v_feature="hole", h_feature="none")
        warnings = generate_mounting_features(panel, spec)

        assert len(panel.mount_features) > 0, "Expected features on left/right"
        sides_used = {f.side for f in panel.mount_features}
        assert sides_used <= {"left", "right"}, (
            f"Holes should only appear on left/right, got: {sides_used}"
        )
        for f in panel.mount_features:
            assert f.feature_type == "hole"

    def test_h_only_slot_no_v_features(self):
        """V-axis = None, H-axis = Slot → features only on top/bottom."""
        panel = _make_panel()
        spec = _make_dual_spec(v_feature="none", h_feature="slot")
        warnings = generate_mounting_features(panel, spec)

        assert len(panel.mount_features) > 0, "Expected features on top/bottom"
        sides_used = {f.side for f in panel.mount_features}
        assert sides_used <= {"top", "bottom"}, (
            f"Slots should only appear on top/bottom, got: {sides_used}"
        )
        for f in panel.mount_features:
            assert f.feature_type == "slot"

    def test_dual_axis_mixed_features(self):
        """V = L-Slot, H = Hole → L-slots on left/right, holes on top/bottom."""
        panel = _make_panel()
        spec = _make_dual_spec(v_feature="l_slot", h_feature="hole")
        warnings = generate_mounting_features(panel, spec)

        v_features = [f for f in panel.mount_features if f.side in ("left", "right")]
        h_features = [f for f in panel.mount_features if f.side in ("top", "bottom")]

        assert len(v_features) > 0, "Expected L-slot features on left/right"
        assert len(h_features) > 0, "Expected hole features on top/bottom"

        for f in v_features:
            assert f.feature_type == "l_slot", (
                f"Left/right feature should be l_slot, got {f.feature_type}"
            )
        for f in h_features:
            assert f.feature_type == "hole", (
                f"Top/bottom feature should be hole, got {f.feature_type}"
            )

    def test_both_axes_none_no_features(self):
        """V = None, H = None → no features at all."""
        panel = _make_panel()
        spec = _make_dual_spec(v_feature="none", h_feature="none")
        warnings = generate_mounting_features(panel, spec)

        assert len(panel.mount_features) == 0

    def test_v_dimensions_independent_from_h(self):
        """V-axis hole diameter should differ from H-axis hole diameter."""
        panel = _make_panel()
        spec = _make_dual_spec(v_feature="hole", h_feature="hole")
        spec.v_hole_diameter_m = 0.010  # 10 mm
        spec.h_hole_diameter_m = 0.006  # 6 mm

        generate_mounting_features(panel, spec)

        v_holes = [f for f in panel.mount_features if f.side in ("left", "right")]
        h_holes = [f for f in panel.mount_features if f.side in ("top", "bottom")]

        for f in v_holes:
            assert abs(f.diameter_m - 0.010) < 1e-9
        for f in h_holes:
            assert abs(f.diameter_m - 0.006) < 1e-9


# ---------------------------------------------------------------------------
# Tests: Placement mode per axis
# ---------------------------------------------------------------------------

class TestPlacementModes:
    """Ensure pitch vs count modes are independent per axis."""

    def test_v_pitch_h_count(self):
        """V uses pitch, H uses count — both should produce valid features."""
        panel = _make_panel()
        spec = _make_dual_spec(
            v_feature="hole",
            h_feature="hole",
            v_mode="pitch",
            h_mode="count",
            v_pitch_m=0.50,
            h_count=3,
        )
        generate_mounting_features(panel, spec)

        v_feats = [f for f in panel.mount_features if f.side in ("left", "right")]
        h_feats = [f for f in panel.mount_features if f.side in ("top", "bottom")]

        assert len(v_feats) > 0
        assert len(h_feats) > 0

    def test_count_exact_number(self):
        """H-axis with count=2 on a panel with enough span → exactly 2 per side."""
        panel = _make_panel(gross_w=2.0, gross_h=2.0, flange=0.05)
        spec = _make_dual_spec(
            v_feature="none",
            h_feature="hole",
            h_mode="count",
            h_count=2,
            corner_keepout_m=0.01,
        )
        generate_mounting_features(panel, spec)

        for side_name in ("top", "bottom"):
            side_feats = [f for f in panel.mount_features if f.side == side_name]
            assert len(side_feats) == 2, (
                f"Expected 2 holes on {side_name}, got {len(side_feats)}"
            )


# ---------------------------------------------------------------------------
# Tests: Side enable / disable
# ---------------------------------------------------------------------------

class TestSideFiltering:
    """Verify that unchecking a side eliminates features on that side."""

    def test_disable_left_side(self):
        panel = _make_panel()
        spec = _make_dual_spec(v_feature="hole", h_feature="none")
        spec.side_left = False  # only right

        generate_mounting_features(panel, spec)

        sides_used = {f.side for f in panel.mount_features}
        assert "left" not in sides_used

    def test_disable_all_h_sides(self):
        panel = _make_panel()
        spec = _make_dual_spec(v_feature="none", h_feature="hole")
        spec.side_top = False
        spec.side_bottom = False

        generate_mounting_features(panel, spec)
        assert len(panel.mount_features) == 0


# ---------------------------------------------------------------------------
# Tests: build_mounting_spec_from_ui dispatch
# ---------------------------------------------------------------------------

class TestBuildMountingSpecFromUI:
    """Test that the service function correctly reads the mock UI and
    dispatches V/H parameters into the MountingSpec dataclass."""

    def test_v_hole_h_none(self, mock_app):
        """V = Hole (index 1), H = None (index 0)."""
        from app_ui.app.services.mounting_service import build_mounting_spec_from_ui

        mock_app.mount_v_feature_combo.setCurrentIndex(1)  # Hole
        mock_app.mount_h_feature_combo.setCurrentIndex(0)  # None

        spec = build_mounting_spec_from_ui(mock_app)

        assert spec.v_holes_enabled is True
        assert spec.h_holes_enabled is False
        assert spec.h_feature_key == "none"

    def test_v_none_h_l_slot(self, mock_app):
        """V = None, H = L-Shape Slot (index 4)."""
        from app_ui.app.services.mounting_service import build_mounting_spec_from_ui

        mock_app.mount_v_feature_combo.setCurrentIndex(0)  # None
        mock_app.mount_h_feature_combo.setCurrentIndex(4)  # L-Shape Slot

        spec = build_mounting_spec_from_ui(mock_app)

        assert spec.v_feature_key == "none"
        assert spec.h_l_slot_enabled is True
        assert abs(spec.h_l_slot_length_m - 0.020) < 1e-9

    def test_both_axes_independent_pitch(self, mock_app):
        """V pitch=200mm, H pitch=400mm → stored in metres independently."""
        from app_ui.app.services.mounting_service import build_mounting_spec_from_ui

        mock_app.mount_v_feature_combo.setCurrentIndex(1)  # Hole
        mock_app.mount_h_feature_combo.setCurrentIndex(1)  # Hole
        mock_app.mount_v_pitch_edit.setText("200")
        mock_app.mount_h_pitch_edit.setText("400")

        spec = build_mounting_spec_from_ui(mock_app)

        assert abs(spec.v_pitch_m - 0.200) < 1e-9
        assert abs(spec.h_pitch_m - 0.400) < 1e-9

    def test_count_mode_parsed_correctly(self, mock_app):
        """V mode = Count(N) → reads v_count_edit."""
        from app_ui.app.services.mounting_service import build_mounting_spec_from_ui

        mock_app.mount_v_feature_combo.setCurrentIndex(1)  # Hole
        mock_app.mount_v_mode_combo.setCurrentIndex(1)  # Count (N)
        mock_app.mount_v_count_edit.setText("5")

        spec = build_mounting_spec_from_ui(mock_app)

        assert spec.v_placement_mode == "count"
        assert spec.v_count_n == 5
