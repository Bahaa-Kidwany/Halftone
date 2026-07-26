"""
Test Suite 3 — Unit Conversion Boundary (mm → m)
==================================================
Validates that UI millimeter inputs are correctly converted to meters
in pipeline_service.collect_pipeline_config() and
mounting_service.build_mounting_spec_from_ui().

Key fix validated:
  Bug #2: Unit standardization — several fields (flange, spacing, edge
  clearances, mounting dimensions) are entered in mm in the UI but must
  be stored in metres in the backend config.  A missing / incorrect
  division by 1000 breaks the entire geometry pipeline.
"""
from __future__ import annotations

import pytest

import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from conftest import FakeCheckBox, FakeComboBox, FakeLineEdit


# ---------------------------------------------------------------------------
# Tests: pipeline_service.collect_pipeline_config conversions
# ---------------------------------------------------------------------------

class TestPipelineUnitConversions:
    """Verify mm→m conversion in collect_pipeline_config()."""

    def test_flange_mm_to_m(self, mock_app):
        from app_ui.app.services.pipeline_service import collect_pipeline_config

        mock_app.flange_all_edit.setText("50")
        cfg = collect_pipeline_config(mock_app)
        assert abs(cfg.flange_all - 0.050) < 1e-9, (
            f"Flange 50 mm should → 0.050 m, got {cfg.flange_all}"
        )

    def test_spacing_mm_to_m(self, mock_app):
        from app_ui.app.services.pipeline_service import collect_pipeline_config

        mock_app.spacing_edit.setText("100")
        cfg = collect_pipeline_config(mock_app)
        assert abs(cfg.spacing_m - 0.100) < 1e-9, (
            f"Spacing 100 mm should → 0.100 m, got {cfg.spacing_m}"
        )

    def test_edge_margin_mm_to_m(self, mock_app):
        from app_ui.app.services.pipeline_service import collect_pipeline_config

        mock_app.edge_margin_edit.setText("10")
        cfg = collect_pipeline_config(mock_app)
        assert abs(cfg.edge_margin_m - 0.010) < 1e-9

    def test_cell_size_mm_to_m(self, mock_app):
        from app_ui.app.services.pipeline_service import collect_pipeline_config

        mock_app.cell_size_edit.setText("25")
        cfg = collect_pipeline_config(mock_app)
        assert abs(cfg.cell_size_m - 0.025) < 1e-9

    def test_solid_threshold_spinbox_is_used(self, mock_app):
        from app_ui.app.services.pipeline_service import collect_pipeline_config

        mock_app.solid_threshold_spinbox.setValue(0.42)
        cfg = collect_pipeline_config(mock_app)
        assert abs(cfg.solid_threshold - 0.42) < 1e-9

    def test_max_size_clamped_to_cell_size(self, mock_app):
        from app_ui.app.services.pipeline_service import collect_pipeline_config

        mock_app.cell_size_edit.setText("10")
        mock_app.max_size_edit.setText("15")
        cfg = collect_pipeline_config(mock_app)
        assert abs(cfg.cell_size_m - 0.010) < 1e-9
        assert abs(cfg.requested_cell_size_m - 0.010) < 1e-9
        assert abs(cfg.max_size_mm - 10.0) < 1e-9

    def test_min_size_is_repaired_down_to_clamped_max(self, mock_app):
        from app_ui.app.services.pipeline_service import collect_pipeline_config

        mock_app.cell_size_edit.setText("10")
        mock_app.min_size_edit.setText("12")
        mock_app.max_size_edit.setText("15")
        cfg = collect_pipeline_config(mock_app)

        assert abs(cfg.min_size_mm - 10.0) < 1e-9
        assert abs(cfg.max_size_mm - 10.0) < 1e-9

    def test_offset_xy_mm_to_m(self, mock_app):
        from app_ui.app.services.pipeline_service import collect_pipeline_config

        mock_app.offset_x_edit.setText("15")
        mock_app.offset_y_edit.setText("20")
        cfg = collect_pipeline_config(mock_app)
        assert abs(cfg.offset_x_m - 0.015) < 1e-9
        assert abs(cfg.offset_y_m - 0.020) < 1e-9

    def test_image_fit_mode_is_fixed_for_composed_image(self, mock_app):
        from app_ui.app.services.pipeline_service import collect_pipeline_config

        cfg = collect_pipeline_config(mock_app)
        assert cfg.image_fit_mode == "Stretch/Squeeze"

    def test_panel_thickness_mm_to_m(self, mock_app):
        from app_ui.app.services.pipeline_service import panel_thickness_m

        mock_app.panel_thickness_edit.setText("2.0")
        result = panel_thickness_m(mock_app)
        assert abs(result - 0.002) < 1e-9

    def test_facade_dimensions_already_in_m(self, mock_app):
        """Facade width/height are entered in metres — must NOT be divided."""
        from app_ui.app.services.pipeline_service import collect_pipeline_config

        mock_app.facade_w_edit.setText("8.0")
        mock_app.facade_h_edit.setText("10.0")
        cfg = collect_pipeline_config(mock_app)
        assert abs(cfg.facade_w_m - 8.0) < 1e-9
        assert abs(cfg.facade_h_m - 10.0) < 1e-9


# ---------------------------------------------------------------------------
# Tests: mounting_service unit conversions
# ---------------------------------------------------------------------------

class TestMountingUnitConversions:
    """Verify mm→m conversion in build_mounting_spec_from_ui()."""

    def test_edge_clearances_mm_to_m(self, mock_app):
        from app_ui.app.services.mounting_service import build_mounting_spec_from_ui

        mock_app.ec_top_edit.setText("15")
        mock_app.ec_bottom_edit.setText("20")
        mock_app.ec_left_edit.setText("25")
        mock_app.ec_right_edit.setText("30")

        spec = build_mounting_spec_from_ui(mock_app)
        assert abs(spec.edge_clear_top_m - 0.015) < 1e-9
        assert abs(spec.edge_clear_bottom_m - 0.020) < 1e-9
        assert abs(spec.edge_clear_left_m - 0.025) < 1e-9
        assert abs(spec.edge_clear_right_m - 0.030) < 1e-9

    def test_corner_keepout_mm_to_m(self, mock_app):
        from app_ui.app.services.mounting_service import build_mounting_spec_from_ui

        mock_app.mount_corner_keepout_edit.setText("30")
        spec = build_mounting_spec_from_ui(mock_app)
        assert abs(spec.corner_keepout_m - 0.030) < 1e-9

    def test_v_hole_diameter_mm_to_m(self, mock_app):
        from app_ui.app.services.mounting_service import build_mounting_spec_from_ui

        mock_app.mount_v_feature_combo.setCurrentIndex(1)  # Hole
        mock_app.mount_v_feature_pages["hole"]["hole_diameter_edit"].setText("8")

        spec = build_mounting_spec_from_ui(mock_app)
        assert abs(spec.v_hole_diameter_m - 0.008) < 1e-9

    def test_h_slot_dimensions_mm_to_m(self, mock_app):
        from app_ui.app.services.mounting_service import build_mounting_spec_from_ui

        mock_app.mount_h_feature_combo.setCurrentIndex(2)  # Slot
        mock_app.mount_h_feature_pages["slot"]["slot_width_edit"].setText("6")
        mock_app.mount_h_feature_pages["slot"]["slot_length_edit"].setText("16")

        spec = build_mounting_spec_from_ui(mock_app)
        assert abs(spec.h_slot_width_m - 0.006) < 1e-9
        assert abs(spec.h_slot_length_m - 0.016) < 1e-9

    def test_v_l_slot_dimensions_mm_to_m(self, mock_app):
        from app_ui.app.services.mounting_service import build_mounting_spec_from_ui

        mock_app.mount_v_feature_combo.setCurrentIndex(4)  # L-Shape Slot
        mock_app.mount_v_feature_pages["l_slot"]["l_slot_length_edit"].setText("20")
        mock_app.mount_v_feature_pages["l_slot"]["l_slot_width_edit"].setText("12")
        mock_app.mount_v_feature_pages["l_slot"]["l_slot_track_edit"].setText("6")

        spec = build_mounting_spec_from_ui(mock_app)
        assert abs(spec.v_l_slot_length_m - 0.020) < 1e-9
        assert abs(spec.v_l_slot_width_m - 0.012) < 1e-9
        assert abs(spec.v_l_slot_track_m - 0.006) < 1e-9

    def test_h_tab_dimensions_mm_to_m(self, mock_app):
        from app_ui.app.services.mounting_service import build_mounting_spec_from_ui

        mock_app.mount_h_feature_combo.setCurrentIndex(3)  # Tab
        mock_app.mount_h_feature_pages["tab"]["tab_width_edit"].setText("12")
        mock_app.mount_h_feature_pages["tab"]["tab_height_edit"].setText("6")
        mock_app.mount_h_feature_pages["tab"]["tab_inset_edit"].setText("2")

        spec = build_mounting_spec_from_ui(mock_app)
        assert abs(spec.h_tab_width_m - 0.012) < 1e-9
        assert abs(spec.h_tab_height_m - 0.006) < 1e-9
        assert abs(spec.h_tab_inset_m - 0.002) < 1e-9

    def test_v_pitch_mm_to_m(self, mock_app):
        from app_ui.app.services.mounting_service import build_mounting_spec_from_ui

        mock_app.mount_v_feature_combo.setCurrentIndex(1)  # Hole
        mock_app.mount_v_pitch_edit.setText("250")

        spec = build_mounting_spec_from_ui(mock_app)
        assert abs(spec.v_pitch_m - 0.250) < 1e-9

    def test_edge_offset_manual_mm_to_m(self, mock_app):
        from app_ui.app.services.mounting_service import build_mounting_spec_from_ui

        mock_app.mount_edge_offset_auto_checkbox.setChecked(False)
        mock_app.mount_edge_offset_edit.setText("10")

        spec = build_mounting_spec_from_ui(mock_app)
        assert spec.edge_offset_auto is False
        assert abs(spec.edge_offset_m - 0.010) < 1e-9

    def test_numbering_text_size_mm_to_m(self, mock_app):
        from app_ui.app.services.mounting_service import build_mounting_spec_from_ui

        mock_app.mount_numbering_checkbox.setChecked(True)
        mock_app.mount_numbering_text_size_edit.setText("6")

        spec = build_mounting_spec_from_ui(mock_app)
        assert abs(spec.numbering_text_size_m - 0.006) < 1e-9


# ---------------------------------------------------------------------------
# Tests: Validation errors (boundary values)
# ---------------------------------------------------------------------------

class TestValidationBoundaries:
    """Ensure negative/zero inputs raise ValueError."""

    def test_negative_flange_raises(self, mock_app):
        from app_ui.app.services.pipeline_service import collect_pipeline_config

        mock_app.flange_all_edit.setText("-5")
        with pytest.raises(ValueError, match="Flange"):
            collect_pipeline_config(mock_app)

    def test_symmetry_custom_flange_clamping(self, mock_app):
        from app_ui.app.services.pipeline_service import collect_pipeline_config

        # 1: Symmetry (Custom)
        mock_app.panel_mode_combo.setCurrentIndex(1)
        # 2: 1.5 x 3 (max flange = min(1.5, 3.0)/2 - 0.001 = 0.749m = 749.0mm)
        mock_app.std_panel_combo.setCurrentIndex(2)
        mock_app.flange_all_edit.setText("1000")

        cfg = collect_pipeline_config(mock_app)
        assert abs(cfg.flange_all - 0.749) < 1e-9
        assert mock_app.flange_all_edit.text() == "749.0"

    def test_zero_panel_thickness_raises(self, mock_app):
        from app_ui.app.services.pipeline_service import panel_thickness_m

        mock_app.panel_thickness_edit.setText("0")
        with pytest.raises(ValueError, match="thickness"):
            panel_thickness_m(mock_app)

    def test_negative_edge_clearance_raises(self, mock_app):
        from app_ui.app.services.mounting_service import build_mounting_spec_from_ui

        mock_app.ec_top_edit.setText("-1")
        with pytest.raises(ValueError, match="[Ee]dge clearance"):
            build_mounting_spec_from_ui(mock_app)

    def test_zero_hole_diameter_raises(self, mock_app):
        from app_ui.app.services.mounting_service import build_mounting_spec_from_ui

        mock_app.mount_v_feature_combo.setCurrentIndex(1)  # Hole
        mock_app.mount_v_feature_pages["hole"]["hole_diameter_edit"].setText("0")

        with pytest.raises(ValueError, match="[Hh]ole diameter"):
            build_mounting_spec_from_ui(mock_app)

    def test_slot_length_less_than_width_raises(self, mock_app):
        from app_ui.app.services.mounting_service import build_mounting_spec_from_ui

        mock_app.mount_v_feature_combo.setCurrentIndex(2)  # Slot
        mock_app.mount_v_feature_pages["slot"]["slot_width_edit"].setText("16")
        mock_app.mount_v_feature_pages["slot"]["slot_length_edit"].setText("6")

        with pytest.raises(ValueError, match="[Ss]lot"):
            build_mounting_spec_from_ui(mock_app)

    def test_l_slot_track_wider_than_length_raises(self, mock_app):
        from app_ui.app.services.mounting_service import build_mounting_spec_from_ui

        mock_app.mount_v_feature_combo.setCurrentIndex(4)  # L-Shape Slot
        mock_app.mount_v_feature_pages["l_slot"]["l_slot_length_edit"].setText("10")
        mock_app.mount_v_feature_pages["l_slot"]["l_slot_width_edit"].setText("8")
        mock_app.mount_v_feature_pages["l_slot"]["l_slot_track_edit"].setText("12")

        with pytest.raises(ValueError, match="[Tt]rack"):
            build_mounting_spec_from_ui(mock_app)


class TestMountingValueAdvice:
    def test_positive_count_rounds_to_nearest_whole_number(self):
        from app_ui.app.services.mounting_service import evaluate_mounting_value

        advice = evaluate_mounting_value("positive_int", 2.6)

        assert advice.valid is False
        assert advice.nearest_value_mm == 3.0

    def test_slot_width_snaps_down_to_length(self):
        from app_ui.app.services.mounting_service import evaluate_mounting_value

        advice = evaluate_mounting_value("slot_width", 18.0, peers_mm={"length": 16.0})

        assert advice.valid is False
        assert advice.nearest_value_mm == 16.0
        assert "slot length" in advice.reason

    def test_slot_length_snaps_up_to_width(self):
        from app_ui.app.services.mounting_service import evaluate_mounting_value

        advice = evaluate_mounting_value("slot_length", 6.0, peers_mm={"width": 16.0})

        assert advice.valid is False
        assert advice.nearest_value_mm == 16.0
        assert "slot width" in advice.reason

    def test_l_slot_track_snaps_just_below_smaller_leg(self):
        from app_ui.app.services.mounting_service import evaluate_mounting_value

        advice = evaluate_mounting_value(
            "l_slot_track",
            12.0,
            peers_mm={"length": 10.0, "width": 8.0},
        )

        assert advice.valid is False
        assert abs(advice.nearest_value_mm - 7.999) < 1e-9
        assert "less than both" in advice.reason

    def test_l_slot_length_snaps_above_track(self):
        from app_ui.app.services.mounting_service import evaluate_mounting_value

        advice = evaluate_mounting_value(
            "l_slot_length",
            4.0,
            peers_mm={"track": 6.0},
        )

        assert advice.valid is False
        assert abs(advice.nearest_value_mm - 6.001) < 1e-9
        assert "track width" in advice.reason


class TestHalftoneSizeNormalization:
    def test_valid_range_is_unchanged(self):
        from app_ui.app.services.pipeline_service import normalize_halftone_size_bounds

        assert normalize_halftone_size_bounds(25.0, 3.0, 20.0) == (25.0, 3.0, 20.0)

    def test_max_is_clamped_to_cell_size(self):
        from app_ui.app.services.pipeline_service import normalize_halftone_size_bounds

        assert normalize_halftone_size_bounds(10.0, 3.0, 20.0) == (10.0, 3.0, 10.0)

    def test_min_is_repaired_down_to_max(self):
        from app_ui.app.services.pipeline_service import normalize_halftone_size_bounds

        assert normalize_halftone_size_bounds(10.0, 12.0, 20.0) == (10.0, 10.0, 10.0)
