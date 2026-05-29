# Halftone Panel Generator — QA Test Plan & Results

> **Date**: 2026-05-29  
> **Author**: Automated QA — Lead SDET  
> **Scope**: Dual-Axis Mounting Refactor + 3 Critical Bug Fixes  
> **Framework**: `pytest` 9.x on Python 3.13  
> **Status**: ✅ **ALL 73 TESTS PASSING**

---

## 1. Setup & Execution Guide

### 1.1 Prerequisites

```
Python 3.13+
PySide6 >= 6.7.0
pytest >= 9.0
```

### 1.2 Install pytest

```bash
pip install pytest
```

### 1.3 Run the Full Test Suite

```bash
# From the project root: 13 16-2-2026/
python -m pytest tests/ -v
```

### 1.4 Run Individual Test Modules

```bash
python -m pytest tests/test_mounting.py -v    # Dual-axis mounting logic
python -m pytest tests/test_geometry.py -v    # Geometry & orientations
python -m pytest tests/test_units.py -v       # Unit conversion boundary (mm→m)
python -m pytest tests/test_ui_state.py -v    # UI state desync
```

### 1.5 Generate HTML Report (optional)

```bash
pip install pytest-html
python -m pytest tests/ -v --html=qa_report.html --self-contained-html
```

---

## 2. Test Matrix

### 2.1 `test_mounting.py` — Dual-Axis Mounting Logic (13 tests)

| # | Test Class | Test Name | What It Validates | Expected Result |
|---|-----------|-----------|-------------------|-----------------|
| 1 | `TestAxisIsolation` | `test_v_only_hole_no_h_features` | V=Hole, H=None → features only on left/right | Only left/right holes |
| 2 | `TestAxisIsolation` | `test_h_only_slot_no_v_features` | V=None, H=Slot → features only on top/bottom | Only top/bottom slots |
| 3 | `TestAxisIsolation` | `test_dual_axis_mixed_features` | V=L-Slot, H=Hole → correct types per axis | L-slots on L/R, holes on T/B |
| 4 | `TestAxisIsolation` | `test_both_axes_none_no_features` | V=None, H=None → zero features | Empty feature list |
| 5 | `TestAxisIsolation` | `test_v_dimensions_independent_from_h` | V=10mm hole, H=6mm hole → different diameters | Per-axis dimensions preserved |
| 6 | `TestPlacementModes` | `test_v_pitch_h_count` | V=Pitch, H=Count → both produce features | Non-empty features on both |
| 7 | `TestPlacementModes` | `test_count_exact_number` | H count=2 → exactly 2 per horizontal side | 2 features per side |
| 8 | `TestSideFiltering` | `test_disable_left_side` | side_left=False → no features on left | Left excluded |
| 9 | `TestSideFiltering` | `test_disable_all_h_sides` | side_top/bottom=False → no H features | Empty feature list |
| 10 | `TestBuildMountingSpecFromUI` | `test_v_hole_h_none` | UI combos → spec.v_holes_enabled=True | Correct enabled flags |
| 11 | `TestBuildMountingSpecFromUI` | `test_v_none_h_l_slot` | UI combos → spec.h_l_slot_enabled=True | Correct L-slot dimensions |
| 12 | `TestBuildMountingSpecFromUI` | `test_both_axes_independent_pitch` | V=200mm, H=400mm → different pitch_m values | 0.200 / 0.400 metres |
| 13 | `TestBuildMountingSpecFromUI` | `test_count_mode_parsed_correctly` | V mode=Count → reads v_count_edit | count=5, mode="count" |

---

### 2.2 `test_geometry.py` — Geometry & Orientations (18 tests)

| # | Test Class | Test Name | What It Validates | Expected Result |
|---|-----------|-----------|-------------------|-----------------|
| 1 | `TestLShapeBoundingBox` | `test_l_slot_top_side_bbox` | **Bug #1 Fix**: top → bbox = l_length×l_width | 0.020 × 0.012 |
| 2 | `TestLShapeBoundingBox` | `test_l_slot_bottom_side_bbox` | **Bug #1 Fix**: bottom → bbox = l_length×l_width | 0.020 × 0.012 |
| 3 | `TestLShapeBoundingBox` | `test_l_slot_left_side_bbox` | **Bug #1 Fix**: left → bbox = l_width×l_length (swapped) | 0.012 × 0.020 |
| 4 | `TestLShapeBoundingBox` | `test_l_slot_right_side_bbox` | **Bug #1 Fix**: right → bbox = l_width×l_length (swapped) | 0.012 × 0.020 |
| 5 | `TestLShapeEngineGeneration` | `test_v_axis_l_slot_dimensions` | Engine outputs correct L-slot dims on V axis | l_length/width/track match |
| 6 | `TestLShapeEngineGeneration` | `test_h_axis_l_slot_dimensions` | Engine outputs correct L-slot dims on H axis | l_length/width/track match |
| 7 | `TestSlotOrientation` | `test_slot_top_bottom_long_axis_is_horizontal` | Slot L runs along edge on top/bottom | bbox width = slot_l_m |
| 8 | `TestSlotOrientation` | `test_slot_left_right_long_axis_is_vertical` | Slot L runs along edge on left/right | bbox height = slot_l_m |
| 9 | `TestTabOrientation` | `test_tab_top_side` | Tab w/h orientation on top edge | w=horizontal, h=vertical |
| 10 | `TestTabOrientation` | `test_tab_left_side` | Tab w/h swap on left edge | h=horizontal, w=vertical |
| 11-14 | `TestHoleBbox` | `test_hole_bbox_is_square_on_all_sides[left/right/top/bottom]` | Hole bbox is always diameter×diameter | Square bbox on all sides |
| 15-18 | `TestFeaturePlacement` | `test_features_inside_flange_band[hole/slot/tab/l_slot]` | All features fit inside gross, outside net | No bbox exceeds panel boundary |

---

### 2.3 `test_units.py` — Unit Conversion Boundary (22 tests)

| # | Test Class | Test Name | What It Validates | Expected Result |
|---|-----------|-----------|-------------------|-----------------|
| 1 | `TestPipelineUnitConversions` | `test_flange_mm_to_m` | **Bug #2 Fix**: Flange 50mm → 0.050m | 0.050 |
| 2 | `TestPipelineUnitConversions` | `test_spacing_mm_to_m` | **Bug #2 Fix**: Spacing 100mm → 0.100m | 0.100 |
| 3 | `TestPipelineUnitConversions` | `test_edge_margin_mm_to_m` | Edge margin 10mm → 0.010m | 0.010 |
| 4 | `TestPipelineUnitConversions` | `test_cell_size_mm_to_m` | Cell size 25mm → 0.025m | 0.025 |
| 5 | `TestPipelineUnitConversions` | `test_offset_xy_mm_to_m` | Offset 15/20mm → 0.015/0.020m | 0.015, 0.020 |
| 6 | `TestPipelineUnitConversions` | `test_panel_thickness_mm_to_m` | Thickness 2mm → 0.002m | 0.002 |
| 7 | `TestPipelineUnitConversions` | `test_facade_dimensions_already_in_m` | Facade w/h remain in metres (NO division) | 8.0, 10.0 |
| 8 | `TestMountingUnitConversions` | `test_edge_clearances_mm_to_m` | 4× clearances mm→m | 0.015/0.020/0.025/0.030 |
| 9 | `TestMountingUnitConversions` | `test_corner_keepout_mm_to_m` | Keepout 30mm → 0.030m | 0.030 |
| 10 | `TestMountingUnitConversions` | `test_v_hole_diameter_mm_to_m` | V-axis hole 8mm → 0.008m | 0.008 |
| 11 | `TestMountingUnitConversions` | `test_h_slot_dimensions_mm_to_m` | H-axis slot w/l mm→m | 0.006/0.016 |
| 12 | `TestMountingUnitConversions` | `test_v_l_slot_dimensions_mm_to_m` | V-axis L-slot dims mm→m | 0.020/0.012/0.006 |
| 13 | `TestMountingUnitConversions` | `test_h_tab_dimensions_mm_to_m` | H-axis tab dims mm→m | 0.012/0.006/0.002 |
| 14 | `TestMountingUnitConversions` | `test_v_pitch_mm_to_m` | V-axis pitch 250mm → 0.250m | 0.250 |
| 15 | `TestMountingUnitConversions` | `test_edge_offset_manual_mm_to_m` | Manual offset 10mm → 0.010m | 0.010 |
| 16 | `TestMountingUnitConversions` | `test_numbering_text_size_mm_to_m` | Text size 6mm → 0.006m | 0.006 |
| 17 | `TestValidationBoundaries` | `test_negative_flange_raises` | Flange = -5mm | `ValueError` raised |
| 18 | `TestValidationBoundaries` | `test_zero_panel_thickness_raises` | Thickness = 0mm | `ValueError` raised |
| 19 | `TestValidationBoundaries` | `test_negative_edge_clearance_raises` | Clearance = -1mm | `ValueError` raised |
| 20 | `TestValidationBoundaries` | `test_zero_hole_diameter_raises` | Hole = 0mm | `ValueError` raised |
| 21 | `TestValidationBoundaries` | `test_slot_length_less_than_width_raises` | Slot W=16 > L=6 | `ValueError` raised |
| 22 | `TestValidationBoundaries` | `test_l_slot_track_wider_than_length_raises` | Track > L-Length | `ValueError` raised |

---

### 2.4 `test_ui_state.py` — UI State Desync (20 tests)

| # | Test Class | Test Name | What It Validates | Expected Result |
|---|-----------|-----------|-------------------|-----------------|
| 1 | `TestPostRestoreSyncCalls` | `test_view_mode_handler_called` | **Bug #3 Fix**: on_view_mode_changed called | Handler in call log |
| 2 | `TestPostRestoreSyncCalls` | `test_mount_v_feature_handler_called` | on_mount_v_feature_changed called after restore | Handler in call log |
| 3 | `TestPostRestoreSyncCalls` | `test_mount_h_feature_handler_called` | on_mount_h_feature_changed called after restore | Handler in call log |
| 4 | `TestPostRestoreSyncCalls` | `test_mounting_enabled_handler_called` | on_mounting_enabled_changed called | Handler in call log |
| 5 | `TestPostRestoreSyncCalls` | `test_size_step_handler_called` | on_size_step_mode_changed called | Handler in call log |
| 6 | `TestViewModeDesync` | `test_restore_sheet_view_syncs_variable` | **Bug #3 Fix**: Sheet View combo → view_mode="Sheet" | "Sheet" |
| 7 | `TestViewModeDesync` | `test_restore_facade_view_keeps_facade` | Facade View combo → view_mode="Facade" | "Facade" |
| 8 | `TestViewModeDesync` | `test_no_state_keeps_default` | None state → default preserved | "Facade" |
| 9 | `TestCaptureApplyRoundtrip` | `test_line_edit_roundtrip` | Capture+apply preserves QLineEdit text | Value unchanged |
| 10 | `TestCaptureApplyRoundtrip` | `test_combo_roundtrip` | Capture+apply preserves QComboBox index/text | Value unchanged |
| 11 | `TestCaptureApplyRoundtrip` | `test_checkbox_roundtrip` | Capture+apply preserves QCheckBox state | Value unchanged |
| 12 | `TestCaptureApplyRoundtrip` | `test_slider_roundtrip` | Capture+apply preserves QSlider value | Value unchanged |
| 13 | `TestNestedWidgetResolution` | `test_resolve_v_hole_diameter` | Nested key resolution for V axis pages | Widget found, text="8" |
| 14 | `TestNestedWidgetResolution` | `test_resolve_h_hole_diameter` | Nested key resolution for H axis pages | Widget found, text="8" |
| 15 | `TestNestedWidgetResolution` | `test_resolve_nonexistent_returns_none` | Invalid nested key → None | None |
| 16 | `TestNestedWidgetResolution` | `test_resolve_top_level_attr` | Top-level attr lookup works | FakeComboBox found |
| 17 | `TestStateEdgeCases` | `test_apply_none_state_is_noop` | None state does not crash | No exception |
| 18 | `TestStateEdgeCases` | `test_apply_empty_values_triggers_handlers` | Empty values still triggers post-restore handlers | Handlers called |
| 19 | `TestStateEdgeCases` | `test_apply_invalid_key_skipped` | Unknown widget key is silently skipped | No exception |
| 20 | `TestStateEdgeCases` | `test_apply_wrong_kind_is_noop` | Wrong payload kind → widget unchanged | Original value preserved |

---

## 3. Coverage Summary

### 3.1 Bug Fixes Validated

| Bug # | Description | Test File | Key Tests |
|-------|-------------|-----------|-----------|
| **#1** | L-Shape vertex orientations (`hw`/`hh` swap for V vs H edges) | `test_geometry.py` | `TestLShapeBoundingBox` (4 tests) |
| **#2** | Unit standardization mm→m boundary | `test_units.py` | `TestPipelineUnitConversions` + `TestMountingUnitConversions` (16 tests) |
| **#3** | UI State desync on startup (view_mode combo) | `test_ui_state.py` | `TestViewModeDesync` + `TestPostRestoreSyncCalls` (8 tests) |

### 3.2 Architectural Refactor Validated

| Refactor Area | Test File | Key Tests |
|--------------|-----------|-----------|
| Dual-axis `v_*`/`h_*` parameter isolation | `test_mounting.py` | `TestAxisIsolation` (5 tests) |
| Independent placement modes per axis | `test_mounting.py` | `TestPlacementModes` (2 tests) |
| Side enable/disable filtering | `test_mounting.py` | `TestSideFiltering` (2 tests) |
| `build_mounting_spec_from_ui` service | `test_mounting.py` | `TestBuildMountingSpecFromUI` (4 tests) |
| Nested widget resolution (dual-axis pages) | `test_ui_state.py` | `TestNestedWidgetResolution` (4 tests) |
| Feature bounding box orientation | `test_geometry.py` | All orientation classes (10 tests) |
| Flange band containment | `test_geometry.py` | `TestFeaturePlacement` (4 parametrised) |

### 3.3 Source Files Covered

| Source File | Tests Touching It |
|------------|------------------|
| [`panels.py`](file:///d:/pr/Halftone/13%2016-2-2026/panels.py) | `test_geometry.py`, `test_mounting.py` |
| [`services/mounting_service.py`](file:///d:/pr/Halftone/13%2016-2-2026/app_ui/app/services/mounting_service.py) | `test_mounting.py`, `test_units.py` |
| [`services/pipeline_service.py`](file:///d:/pr/Halftone/13%2016-2-2026/app_ui/app/services/pipeline_service.py) | `test_units.py` |
| [`services/ui_state_service.py`](file:///d:/pr/Halftone/13%2016-2-2026/app_ui/app/services/ui_state_service.py) | `test_ui_state.py` |
| [`render/shape_drawer.py`](file:///d:/pr/Halftone/13%2016-2-2026/app_ui/app/render/shape_drawer.py) | Indirectly via `test_geometry.py` (same bbox math) |
| [`mixins_mounting.py`](file:///d:/pr/Halftone/13%2016-2-2026/app_ui/app/mixins_mounting.py) | `test_mounting.py` (feature key mapping) |

---

## 4. Execution Results

```
============================= test session starts =============================
platform win32 -- Python 3.13.13, pytest-9.0.2
collected 73 items

tests/test_geometry.py  ..................                              [ 24%]
tests/test_mounting.py  .............                                   [ 42%]
tests/test_ui_state.py  ....................                            [ 69%]
tests/test_units.py     ......................                          [100%]

============================= 73 passed in 0.40s ==============================
```

> ✅ **All 73 tests passed** — zero failures, zero warnings.

---

## 5. Test Architecture Notes

### 5.1 No QApplication Required

All tests run without a live Qt event loop. The `conftest.py` provides lightweight
fake widget classes (`FakeLineEdit`, `FakeComboBox`, `FakeCheckBox`, `FakeSlider`,
`FakeStackedWidget`) that implement just enough of the Qt widget interface for the
service layer to consume. This makes the suite:

- **Fast** — 0.4s total execution
- **CI-friendly** — no display server needed
- **Deterministic** — no Qt signal timing issues

### 5.2 Monkeypatching Strategy

`test_ui_state.py` uses `unittest.mock.patch` to replace `_apply_widget_state`
(which internally calls `QSignalBlocker`) with a pure-Python equivalent. This lets
us test the critical post-restore handler dispatch logic without a real Qt runtime.

### 5.3 Fixture Design

The `mock_app` fixture in `conftest.py` constructs a `SimpleNamespace` with all the
widget attributes that `mounting_service.build_mounting_spec_from_ui()` and
`pipeline_service.collect_pipeline_config()` read. Individual tests mutate specific
widgets (e.g., setting combo indexes, editing line edit text) to test different scenarios.
