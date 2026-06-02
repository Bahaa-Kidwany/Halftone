# Mounting System Update Guide

> **Release scope**: Edge Clearance (Nesting) bug fix + L-Shape Slot new feature.  
> **Files changed**: 8 source files across the data model, UI, service layer, and all three renderers (preview, SVG, DXF).

---

## Part 1 — Technical Changelog

### 1.1 Bug Fix: Edge Clearance / Net-Area Distribution

#### Root Cause

Mounting features were distributed across the **Gross Area** of each panel.  
The tangential span calculation in `_side_span()` (`panels.py:446`) passed the full
`gross_rect` dimension into `_center_positions()`, with only `corner_keepout_m` as
an inset. No edge-clearance term was applied, so features could be placed within the
trim zones at the ends of each panel edge.

#### Changes — `panels.py`

| Item | Before | After |
|------|--------|-------|
| `MountingSpec` | No clearance fields | 4 new fields: `edge_clear_top_m`, `edge_clear_bottom_m`, `edge_clear_left_m`, `edge_clear_right_m` (all default `0.0 m`) |
| `_side_span()` | Returned `ref.y_m + k … ref.y_m + ref.h_m - k` for left/right sides (gross-only) | Subtracts the **matching per-side clearances** before adding `corner_keepout` |

**Corrected math** (all values in metres):

```
For "left" / "right" sides  (tangential axis = Y):
    span_start = ref.y_m + edge_clear_top_m    + corner_keepout_m
    span_end   = ref.y_m + ref.h_m - edge_clear_bottom_m - corner_keepout_m

For "top" / "bottom" sides  (tangential axis = X):
    span_start = ref.x_m + edge_clear_left_m   + corner_keepout_m
    span_end   = ref.x_m + ref.w_m - edge_clear_right_m - corner_keepout_m
```

The first feature centre is placed at `span_start + half_feature_extent`, so
it is always ≥ `edge_clearance + corner_keepout + half_extent` from the panel edge.

#### UI changes — `mixins_tabs.py`, `mixins_shell.py`

A new **"Edge Clearances (Global)"** group box is appended below the main Mounting
group on the Mounting settings page. It contains four independent `QLineEdit` inputs
(`ec_top_edit`, `ec_bottom_edit`, `ec_left_edit`, `ec_right_edit`), each labelled
in millimetres. The values apply to **all** mounting feature types simultaneously and
trigger a live-preview refresh when changed.

Numeric validators and live-preview wiring were added for all four widgets.

#### Service layer — `mounting_service.py`

`build_mounting_spec_from_ui()` now reads the four clearance widgets from top-level
app attributes (before reading the per-feature page) and populates the corresponding
`MountingSpec` fields.

---

### 1.2 New Feature: L-Shape Slot

#### Data Model — `panels.py`

| Item | Change |
|------|--------|
| `MountFeatureType` | Added `"l_slot"` to the `Literal` union |
| `MountFeature` | 3 new fields: `l_length_m`, `l_width_m`, `l_track_m` |
| `MountingSpec` | 4 new fields: `l_slot_enabled`, `l_slot_length_m`, `l_slot_width_m`, `l_slot_track_m` |
| `_feature_bbox()` | New `l_slot` branch — bounding box is `l_length × l_width`; axes swap for left/right sides |
| `_add_feature_for_side()` | New `l_slot` placement block; normal extent = `l_slot_width_m`, tangential half-extent = `l_slot_length_m / 2` |
| `generate_mounting_features()` | `has_any_type` guard updated to include `l_slot_enabled` |

#### Geometry & Auto-Mirror Logic

The L-Shape slot is a closed 6-vertex polygon. The **short arm (stem)** always points
**inward** — toward the panel interior — regardless of which side the feature is placed on:

| Side | Long axis runs along | Short arm (stem) points |
|------|---------------------|------------------------|
| `top` | X (horizontal) | Downward (+Y in SVG) |
| `bottom` | X (horizontal) | Upward (−Y) |
| `left` | Y (vertical) | Rightward (+X) |
| `right` | Y (vertical) | Leftward (−X) |

This mirroring is implemented identically in all three renderers (preview, SVG, DXF) via
four explicit vertex lists selected by `feature.side`.

#### UI changes — `mixins_tabs.py`, `mixins_mounting.py`

- `mount_feature_type_combo` now includes **"L-Shape Slot"** as the 4th item.
- The page-creation loop iterates `["hole", "slot", "tab", "l_slot"]`.
- A dedicated parameter page is created for `l_slot` with three inputs:
  - **L-Length (mm)** — length of the long arm (runs along the panel edge), default 20 mm
  - **L-Width (mm)** — depth of the short arm (into the flange), default 12 mm
  - **Track width (mm)** — width of both arms (the "stroke" of the L), default 6 mm
- `_current_mount_feature_key()` detects `"l-shape"` in the combo text.

#### Service layer — `mounting_service.py`

New `elif spec.l_slot_enabled` branch parses the three L-slot parameter inputs with
validation:
- All dimensions must be > 0.
- Track width must be strictly less than both L-Length and L-Width (otherwise the
  shape degenerates).

#### Renderers

All three renderers use the same 4-case mirroring logic:

| Renderer | File | Function |
|----------|------|---------|
| Qt preview | `app_ui/app/render/shape_drawer.py` | `draw_mount_feature_preview()` |
| SVG export | `exporters.py` | `_l_slot_svg_points()` → `_mount_feature_svg_elements()` |
| DXF export | `exporters_dxf.py` | `_l_slot_dxf_points()` → `_add_mount_feature()` |

SVG output: `<polygon>` element with 6 coordinate pairs.  
DXF output: closed `LWPOLYLINE` entity with 7 vertices on the `MOUNT` layer (color 1).  
Preview: `QPolygonF` with a semi-transparent orange fill (RGBA 194, 91, 0, 70).

---

## Part 2 — User Guide

### 2.1 Setting Edge Clearances

Edge clearances define a **no-feature zone** at each end of a panel edge. Features are
only distributed within the space that remains after the clearances have been trimmed.

**How to set them:**

1. Open the **Mounting** settings page (right panel, wrench icon).
2. Scroll down to the **"Edge Clearances (Global)"** group below the main Mounting group.
3. Enter values in millimetres for each of the four sides:

   | Field | Effect |
   |-------|--------|
   | **Top clearance** | No features within this distance from the top end of any left/right side run |
   | **Bottom clearance** | No features within this distance from the bottom end of any left/right side run |
   | **Left clearance** | No features within this distance from the left end of any top/bottom side run |
   | **Right clearance** | No features within this distance from the right end of any top/bottom side run |

4. The preview updates automatically. Features that previously extended into the trim
   zone will now be pushed inward or removed.

> **Tip**: For a symmetrical 50 mm trim on all sides, set all four clearances to `50`.  
> **Tip**: These values stack with the **Corner Keepout** setting. The effective
> protected zone is `clearance + corner_keepout` from each corner.

**Example — 2 m wide panel, Top/Bottom sides, Left/Right clearance = 50 mm:**

```
Gross width:          2000 mm
Left clearance:         50 mm  →  first feature centre ≥ 50 + keepout + half_D from left edge
Right clearance:        50 mm  →  last  feature centre ≤ 1950 − keepout − half_D from left edge
Net distribution zone:   1900 mm  (vs. 1940 mm without clearances at keepout = 30 mm)
```

---

### 2.2 Using L-Shape Slots

The **L-Shape Slot** is a new punched mounting shape for applications where a standard
round hole or oblong slot does not provide sufficient registration or panel retention.

**How to use:**

1. Enable Mounting (check **"Enable Mounting"**).
2. In the **Feature Type** dropdown, select **"L-Shape Slot"**.
3. Three parameters appear:

   | Parameter | Description | Recommended starting value |
   |-----------|-------------|---------------------------|
   | **L-Length (mm)** | Total length of the long arm. Runs parallel to the panel edge. | 20 mm |
   | **L-Width (mm)** | Total depth of the short arm. Penetrates into the flange. | 12 mm |
   | **Track width (mm)** | Width (stroke) of both arms. Must be less than both L-Length and L-Width. | 6 mm |

4. Configure the remaining shared settings (Reference, Sides, Placement, Edge Offset)
   as with any other feature type.
5. Click **Preview** or wait for the live-preview to refresh.

**Orientation rules (automatic):**

| Panel side | L-shape arm direction |
|------------|-----------------------|
| Top flange | Long arm runs left-right; short arm points **down** into the panel |
| Bottom flange | Long arm runs left-right; short arm points **up** into the panel |
| Left flange | Long arm runs top-bottom; short arm points **right** into the panel |
| Right flange | Long arm runs top-bottom; short arm points **left** into the panel |

The orientation is set automatically — no manual input is required.

**Validation rules:**

- All three dimensions must be greater than 0.
- Track width must be strictly less than both L-Length and L-Width. If this condition
  is violated, the application will display an error and block export.

**Export behaviour:**

| Export format | L-Slot representation |
|---------------|-----------------------|
| SVG | `<polygon>` element with 6 vertices on the `mounting` group |
| DXF | Closed `LWPOLYLINE` entity on the `MOUNT` layer (color 1, red) |
| 2D Preview | Semi-transparent orange polygon |

---

## Part 3 — Quick Reference: Changed Files

| File | Change summary |
|------|---------------|
| [`panels.py`](13%2016-2-2026/panels.py) | Data model + `_side_span()` fix + L-slot placement logic |
| [`mixins_tabs.py`](13%2016-2-2026/app_ui/app/mixins_tabs.py) | Edge clearance group + L-Shape Slot combo entry |
| [`mixins_mounting.py`](13%2016-2-2026/app_ui/app/mixins_mounting.py) | L-slot parameter page + feature key resolver |
| [`mixins_shell.py`](13%2016-2-2026/app_ui/app/mixins_shell.py) | Clearance widgets wired to live-preview + numeric validators |
| [`mounting_service.py`](13%2016-2-2026/app_ui/app/services/mounting_service.py) | Parse global clearances + parse L-slot parameters |
| [`exporters.py`](13%2016-2-2026/exporters.py) | `_l_slot_svg_points()` helper + SVG dispatch |
| [`exporters_dxf.py`](13%2016-2-2026/exporters_dxf.py) | `_l_slot_dxf_points()` helper + DXF dispatch |
| [`shape_drawer.py`](13%2016-2-2026/app_ui/app/render/shape_drawer.py) | Qt L-slot polygon preview with auto-mirror |
