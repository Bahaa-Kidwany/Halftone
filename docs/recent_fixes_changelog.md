# Halftone — Recent Fixes Changelog

> **Project:** Nesting Hyper Halftone  
> **Date:** 2026-05-28  
> **Scope:** Three critical fixes applied across geometry, units, and UI state management.

---

## Fix 1 — L-Shape Mounting Slot Orientation

### Files Changed
- `exporters.py` — `_l_slot_svg_points()`
- `exporters_dxf.py` — `_l_slot_dxf_points()`
- `app_ui/app/render/shape_drawer.py` — `draw_mount_feature_preview()` (l_slot block)

### Problem

The previous L-slot rendering code had two compounding bugs:

**Bug A — Wrong dimension-to-axis mapping for left/right sides.**  
All four sides shared a single unconditional assignment:
```python
hw = ll * 0.5   # (ll = l_length)
hh = lw * 0.5   # (lw = l_width)
```
For `left`/`right` sides the long arm runs **vertically**. Using `hw = ll/2` made the
bounding box horizontally as wide as the long arm — producing a shape that was far too
wide and far too short (long and short dimensions transposed on the X/Y axes).

**Bug B — "Inward stem" orientation in the vertex geometry.**  
The original vertex sets were built around the description *"the short arm points inward
toward the panel centre"*. This is mechanically backwards: the **entry** (short cut) is
the access slot that faces **outward** so a fastener can be inserted from outside the
building.

### Hardcoded Correct Orientations

The fix removed all mirroring/rotation derivation and replaced each case with an explicit,
purpose-built vertex set. The canonical orientations, specified from a face-on view of the
panel exterior, are:

| Edge | Long arm (longitudinal track) | Entry arm (short cut) |
|------|-------------------------------|----------------------|
| **RIGHT** | Vertical — runs **UP** along the right flange | Points **RIGHT** (outward) at the bottom |
| **LEFT**  | Vertical — runs **UP** along the left flange  | Points **LEFT** (outward) at the bottom |
| **TOP**   | Horizontal — runs **left/right** along the top flange | Points **UP** (outward) at top-left corner |
| **BOTTOM**| Horizontal — runs **left/right** along the bottom flange | Points **DOWN** (outward) at bottom-left corner |

### Dimension Assignments (after fix)

```
# TOP / BOTTOM  →  long arm is horizontal
hw = l_length / 2    # horizontal half-extent (long axis)
hh = l_width  / 2    # vertical half-extent   (entry depth)

# LEFT / RIGHT  →  long arm is vertical
hw = l_width  / 2    # horizontal half-extent (entry depth)
hh = l_length / 2    # vertical half-extent   (long axis)
```

### Example Vertex Set — RIGHT Edge

```python
# Long arm UP on LEFT (inner) side; entry arm at BOTTOM going RIGHT (outward).
# Bounding box: lw wide × ll tall.  hw = lw/2, hh = ll/2.
pts = [
    (cx - hw,       cy - hh),   # top-left  (top of long arm)
    (cx - hw + tw,  cy - hh),   # top-right of long arm
    (cx - hw + tw,  cy + hh - tw),  # inner elbow
    (cx + hw,       cy + hh - tw),  # inner right of entry arm
    (cx + hw,       cy + hh),   # bottom-right (outward)
    (cx - hw,       cy + hh),   # bottom-left
]
```

The identical vertex logic is applied consistently across all three renderers (SVG, DXF,
Qt preview scene). The `_feature_bbox()` function in `panels.py` was already correct and
did not need to change.

---

## Fix 2 — Unit Standardization (m → mm in UI)

### Files Changed
- `app_ui/app/mixins_tabs.py` — labels and default values
- `app_ui/app/mixins_shell.py` — tooltips and signal wiring
- `app_ui/app/services/pipeline_service.py` — unit conversion boundary
- `scripts/golden_baseline.py` — test scenario defaults
- `scripts/golden_compare.py` — test scenario defaults

### Problem

The application mixed meters and millimetres inconsistently across the UI. Fields such as
**Flange**, **Edge Margin**, **Spacing**, **Offset X**, and **Offset Y** were labelled
and defaulted in metres (e.g. `"0.05"` for a 50 mm flange), while fields like **Cell
Size**, **Min/Max Hole Size**, and **Panel Thickness** already used millimetres. This
caused confusion and required users to mentally convert small decimal values.

### Rule Applied

> **All dimensions except the main Facade Width/Height and Panel Width/Height remain in
> metres (m). Every other offset, margin, spacing, or clearance input uses millimetres
> (mm) in the UI only. The internal `PipelineConfig` dataclass and all downstream
> geometry services continue to receive values in metres.**

The conversion boundary is exclusively in `collect_pipeline_config()` inside
`pipeline_service.py`.

### Fields Converted

| Field | Widget | Old UI default | New UI default | Label change |
|-------|--------|---------------|---------------|--------------|
| Flange (all sides) | `flange_all_edit` | `"0.05"` m | `"50"` mm | `All sides (m)` → `All sides (mm)` |
| Edge Margin | `edge_margin_edit` | `"0.01"` m | `"10"` mm | `Edge margin (m)` → `Edge margin (mm)` |
| Spacing | `spacing_edit` | `"0.1"` m | `"100"` mm | `Spacing (m)` → `Spacing (mm)` |
| Offset X | `offset_x_edit` | `"0.0"` m | `"0"` mm | `Offset X (m)` → `Offset X (mm)` |
| Offset Y | `offset_y_edit` | `"0.0"` m | `"0"` mm | `Offset Y (m)` → `Offset Y (mm)` |
| Edge Clearances (×4) | `ec_top/bottom/left/right_edit` | — (new fields) | `"0"` mm | labels already in mm |

### Conversion Code Pattern (pipeline_service.py)

```python
# Before (field accepted metres directly):
flange_all = app._f(app.flange_all_edit, "Flange (m)")

# After (field now holds mm, convert at the boundary):
flange_all_mm = app._f(app.flange_all_edit, "Flange (mm)")
flange_all = flange_all_mm / 1000.0
```

### Signal Performance Improvement (co-applied)

As part of this update, the live-preview signal wiring in `_wire_live_preview_autoupdate`
was split into two groups:

- **Fast inputs** (combos, checkboxes, sliders, dimensionless text): connected to
  `textChanged` / `currentIndexChanged` — fires on every keystroke.
- **Heavy numeric inputs** (the five converted fields + the four edge-clearance fields +
  all mounting feature QLineEdits): connected to `editingFinished` — fires only on
  Enter or focus-out.

This prevents an expensive full panel rebuild on every keystroke when the user is typing
a number like `"150"`.

---

## Fix 3 — UI State Desync: Spacing Input Unresponsive at Startup

### File Changed
- `app_ui/app/services/ui_state_service.py` — `apply_ui_state()`

### Symptom

On first launch, changing the **Spacing** input and pressing Enter would log
`"Preview: updating..."` (confirming the signal fired), but the preview scene would not
visually change. Switching Preview Mode from **Sheet** → **Facade** → **Sheet** would
permanently fix the issue for the rest of the session.

### Root Cause

The bug was a two-layer initialization race caused by `QSignalBlocker`.

**Layer 1 — Hardcoded default vs. saved state:**  
In `__init__`, `self.view_mode` is set to `"Facade"` as a Python instance variable
before any UI restoration:
```python
# mixins_shell.py
self.view_mode = "Facade"   # line 46
```

**Layer 2 — QSignalBlocker suppresses the sync callback:**  
`apply_ui_state()` restores every widget with `QSignalBlocker` active to prevent
spurious cascading signals during the restore loop:
```python
# ui_state_service.py → _apply_widget_state()
blocker = QtCore.QSignalBlocker(widget)
```
When `view_mode_combo` is restored to `"Sheet View"` (index 1),
`setCurrentIndex(1)` fires — but `currentIndexChanged` is blocked. Therefore
`on_view_mode_changed` **never executes**, and `self.view_mode` stays `"Facade"`.

**Layer 3 — Missing post-restore sync:**  
`apply_ui_state()` already manually re-invokes several dependent callbacks after the
restore loop to compensate for blocked signals:
```python
app.on_size_step_mode_changed(...)
app.on_mount_feature_type_changed(...)
app.on_mounting_enabled_changed(...)
app._on_preview_zoom_changed(...)
```
But `on_view_mode_changed` was **absent from this list**.

**Layer 4 — Renderer reads the stale instance variable:**  
In `_render_preview_scene()`, the spacing decision is:
```python
# mixins_preview_render.py, line 82
spacing_m = 0.0 if cfg_data["view_mode"] == "Facade" else float(cfg_data["spacing_m"])
```
`cfg_data["view_mode"]` is populated from `app.view_mode` (the instance variable, not
the combo widget). With `self.view_mode` still `"Facade"`, spacing is clamped to `0.0`
regardless of what the user types.

### Why Toggling Fixed It

When the user manually switches the combo (Sheet → Facade → Sheet), `on_view_mode_changed`
fires normally (no blocker), which finally writes `self.view_mode = "Sheet"`. All
subsequent preview updates then read the correct value.

### The Fix

One line added to the post-restore sync block in `apply_ui_state()`:

```python
# ui_state_service.py — apply_ui_state(), after existing syncs
if hasattr(app, "on_view_mode_changed") and hasattr(app, "view_mode_combo"):
    app.on_view_mode_changed(app.view_mode_combo.currentIndex())
```

This mirrors the exact pattern already used for the other dependent state variables. It
ensures `self.view_mode` is always derived from the combo's actual restored value, never
from the hardcoded `__init__` default.

### General Pattern to Remember

Any time `apply_ui_state()` uses `QSignalBlocker` to restore a widget whose
`currentIndexChanged` / `toggled` / `valueChanged` signal is the **only** mechanism that
writes to a Python instance variable, that instance variable will be stale after restore.
The fix in every such case is to add an explicit manual call in the post-restore sync
block at the bottom of `apply_ui_state()`.

---

*End of changelog.*
