# Halftone — Mounting System Guide

*Covers: Technical Architecture + End-User Guide for the Dual-Axis Mounting Feature*

---

## 1. Overview

The Mounting System generates precision punch/cut features (holes, slots, L-shape slots, and tabs) along the flanged edges of each aluminium panel.

### 1.1 What Changed in This Update

Previously, a **single global dropdown** chose the feature type for **all four edges at once**. This was mechanically impossible in many real-world installations: a panel that uses gravity-drop L-Slots on the left/right edges **cannot** also have L-Slots on the top/bottom edges—they would block removal.

This update introduces **two independent axis groups**:

| Group | Edges | UI Section |
|-------|-------|-----------|
| **Vertical Axis** | Left + Right | *"Left / Right Mounting"* |
| **Horizontal Axis** | Top + Bottom | *"Top / Bottom Mounting"* |

Each axis has its own feature type, dimensions, and placement (pitch/count). Shared settings (reference, sides, keepout, numbering, etc.) apply globally.

---

## 2. Technical Architecture

### 2.1 Data Model — `MountingSpec` (panels.py)

`MountingSpec` is a Python `@dataclass`. Fields are grouped into three logical sections:

#### Global (shared by both axes)
| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `enabled` | bool | False | Master enable/disable |
| `reference` | str | "FLANGE" | Geometry reference: FLANGE / GROSS / NET |
| `side_left/right/top/bottom` | bool | True | Which edges are active |
| `corner_keepout_m` | float | 0.03 | Dead zone at each corner (metres) |
| `edge_clear_top/bottom/left/right_m` | float | 0.0 | Global tangential clearance per edge (metres) |
| `edge_offset_m` | float | 0.0 | Normal offset into flange (metres, if not auto) |
| `edge_offset_auto` | bool | True | Auto-calculate safe mid-flange offset |
| `export_mount_layer` | bool | True | Include MOUNT layer in SVG/DXF export |
| `export_mark_layer` | bool | False | Include MARK layer in SVG/DXF export |
| `numbering_enabled` | bool | False | Add panel number text annotation |
| `numbering_corner` | str | "top_center" | Position of the annotation |
| `numbering_text_size_m` | float | 0.006 | Font size in metres |

#### Vertical Axis (`v_*` prefix — Left / Right edges)
| Field | Default | Description |
|-------|---------|-------------|
| `v_feature_key` | "none" | Active feature: none / hole / slot / tab / l_slot |
| `v_holes/slots/tabs/l_slot_enabled` | False | Boolean flags derived from the key |
| `v_placement_mode` | "pitch" | "pitch" or "count" |
| `v_pitch_m` | 0.30 | Spacing between features (metres) |
| `v_count_n` | 4 | Fixed number of features (when mode=count) |
| `v_hole_diameter_m` | 0.008 | Hole diameter (metres) |
| `v_slot_width/length_m` | 0.006 / 0.016 | Slot dimensions |
| `v_tab_width/height/inset_m` | 0.012 / 0.006 / 0.0 | Tab dimensions |
| `v_l_slot_length/width/track_m` | 0.020 / 0.012 / 0.006 | L-slot dimensions |

#### Horizontal Axis (`h_*` prefix — Top / Bottom edges)
Identical field set with `h_` prefix instead of `v_`.

> **Legacy fields** (`holes_enabled`, `placement_mode`, `pitch_m`, etc.) are kept in the dataclass with safe defaults for backward compatibility with any saved state files. They are **not used** by the geometry engine.

### 2.2 Geometry Engine — `_add_feature_for_side` (panels.py)

The function dispatches on the side string at the very top:

```python
if side in ("left", "right"):
    # Use spec.v_* fields
    p_mode  = spec.v_placement_mode
    hole_d  = spec.v_hole_diameter_m
    ...
else:  # "top" / "bottom"
    # Use spec.h_* fields
    p_mode  = spec.h_placement_mode
    hole_d  = spec.h_hole_diameter_m
    ...
```

This means the renderers (`exporters_svg.py`, `exporters_dxf.py`) require **zero changes** — they consume `MountFeature` instances which already carry the correct geometry.

### 2.3 Guard Logic — `generate_mounting_features` (panels.py)

The old single `has_any_type` check is replaced by a side-aware filter:

```python
has_v_type = spec.v_holes_enabled or spec.v_slots_enabled or ...
has_h_type = spec.h_holes_enabled or spec.h_slots_enabled or ...

sides = [
    s for s in sides
    if (s in ("left", "right") and has_v_type)
    or (s in ("top",  "bottom") and has_h_type)
]
```

A `None` selection on one axis simply produces no features on those edges without raising a warning.

### 2.4 UI Layer

| File | Responsibility |
|------|---------------|
| `mixins_tabs.py` | Builds the three-section Mounting tab (V group, H group, Shared) |
| `mixins_mounting.py` | `_create_mount_dim_page()` factory; axis combo handlers; `on_mounting_enabled_changed()` |
| `services/mounting_service.py` | `build_mounting_spec_from_ui()` — reads all widgets, calls `_populate_axis()` for each axis |
| `services/ui_state_service.py` | State save/restore; iterates both `mount_v_feature_pages` and `mount_h_feature_pages` |
| `mixins_shell.py` | `_wire_live_preview_autoupdate()` — wires all new combos/edits for live preview |

### 2.5 State Persistence

`ui_state_service.py` saves/restores widget values using a string key scheme:

- `mount_v_feature_pages.<feature_key>.<widget_name>` — vertical axis dim pages  
- `mount_h_feature_pages.<feature_key>.<widget_name>` — horizontal axis dim pages  
- `mount_v_feature_combo`, `mount_h_feature_combo` — top-level axis combos  
- `mount_*` — all shared settings widgets

After restore, the post-restore sync block calls:
1. `on_mount_v_feature_changed()` — ensures the V stack shows the correct page
2. `on_mount_h_feature_changed()` — ensures the H stack shows the correct page  
3. `on_mounting_enabled_changed()` — re-applies enabled/disabled states

### 2.6 Golden Test Scripts

`_apply_mount_settings()` in both `golden_baseline.py` and `golden_compare.py` now accepts:

| Key | Description |
|-----|-------------|
| `v_feature` | Vertical feature type text (e.g., `"Hole"`) |
| `v_mode` | `"Pitch (mm)"` or `"Count (N)"` |
| `v_pitch_mm`, `v_count` | Per-axis placement |
| `v_hole_diameter_mm`, `v_slot_*_mm`, etc. | Per-axis dimensions |
| `h_feature`, `h_mode`, `h_pitch_mm`, etc. | Horizontal axis equivalents |
| `feature`, `mode`, `pitch_mm` | **Legacy keys** — still accepted; applied to the V axis as fallback |

---

## 3. End-User Guide

### 3.1 The Mounting Tab Layout

When you open the **Mounting** settings panel (right dock, "Mounting" tab), you will see:

```
☑ Enable Mounting
┌─ Left / Right Mounting (Vertical Axis) ──────────┐
│  Feature Type: [None ▾]                          │
│  ┌──────────────────────────────────────────────┐│
│  │  (dimension fields appear here)              ││
│  └──────────────────────────────────────────────┘│
│  Placement:   [Pitch (mm) ▾]                     │
│  Pitch (mm):  [300      ]                        │
│  Count (N):   [4        ]  (greyed out)          │
└───────────────────────────────────────────────────┘
┌─ Top / Bottom Mounting (Horizontal Axis) ─────────┐
│  Feature Type: [None ▾]                           │
│  … (same layout as above)                         │
└────────────────────────────────────────────────────┘
┌─ Shared Mounting Settings ─────────────────────────┐
│  Reference:         [FLANGE ▾]                    │
│  Sides:             ☑L  ☑R  ☑T  ☑B               │
│  Corner keepout:    [30       ] mm                │
│  ☑ Auto edge offset                               │
│  Edge offset:       [0        ] mm  (greyed out)  │
│  ☑ Export MOUNT layer/group                       │
│  ☐ Export MARK layer/group                        │
│  ☐ Panel numbering                                │
└────────────────────────────────────────────────────┘
┌─ Edge Clearances (Global) ─────────────────────────┐
│  Top / Bottom / Left / Right clearance (mm)       │
└────────────────────────────────────────────────────┘
```

### 3.2 The "None" Option

Both axis combos start at **None**. When an axis is set to None:
- No features are generated on that axis's edges.
- The dimension fields for that axis are hidden (empty page).
- **No warning is emitted** — this is intentional.

Use None to disable one axis entirely without unchecking the L/R or T/B side checkboxes.

### 3.3 Setting Up a Typical Installation

**Example: L-Slots on left/right (gravity drop), plain holes on top/bottom (bolted)**

1. Check **Enable Mounting**.
2. In **Left / Right Mounting**: set Feature Type → `L-Shape Slot`. Enter L-Length, L-Width, Track Width. Set Placement to `Pitch (mm)` and enter e.g. `250`.
3. In **Top / Bottom Mounting**: set Feature Type → `Hole`. Enter Hole Diameter. Set Placement to `Count (N)` and enter e.g. `3`.
4. In **Shared Settings**: verify Reference is `FLANGE`. Uncheck sides you don't need (e.g. uncheck T if the top edge is hidden by a coping).
5. Adjust **Corner keepout** to prevent features from landing in the corners.

### 3.4 Independent Placement Mode

Each axis has its **own Placement combo**:

- **Pitch (mm)**: features are evenly distributed across the net span of the edge with a fixed centre-to-centre spacing.
- **Count (N)**: exactly N features are placed, evenly spaced.

Changing the vertical pitch does **not** affect the horizontal pitch.

### 3.5 Shared Settings — Reference Geometry

The **Reference** combo controls which rectangle the normal offset is measured from:

| Value | Normal measured from |
|-------|---------------------|
| `FLANGE` | The flange fold line (recommended for most installs) |
| `GROSS` | The outer gross edge of the panel |
| `NET` | The inner net (halftone) area boundary |

### 3.6 Edge Clearances

The four clearance fields (Top / Bottom / Left / Right) define a **tangential dead zone** along each edge. For example, a `Left clearance` of `50 mm` means no feature will be placed within 50 mm of the left end of any run (i.e. on top/bottom edges, measured from the left). This is additive with the Corner Keepout.

### 3.7 Export Layers

| Checkbox | Layer/Group in output |
|----------|----------------------|
| Export MOUNT | `MOUNT` — the physical punch/cut shapes |
| Export MARK | `MARK` — centre-mark crosses for verification |

---

## 4. Scenario Dict Reference (for golden test scripts)

```python
{
    "name": "example_dual_mount",
    "facade_w_m": 3.0,
    "facade_h_m": 4.0,
    "dpi": 30,
    "mount": {
        "enabled": True,
        "reference": "FLANGE",
        "left": True, "right": True, "top": True, "bottom": True,
        "keepout_mm": 30,
        "auto_offset": True,
        "export_mount": True,
        "export_mark": False,

        # Vertical axis (left/right edges)
        "v_feature": "L-Shape Slot",
        "v_mode": "Pitch (mm)",
        "v_pitch_mm": 300,
        "v_l_slot_length_mm": 20,
        "v_l_slot_width_mm": 12,
        "v_l_slot_track_mm": 6,

        # Horizontal axis (top/bottom edges)
        "h_feature": "Hole",
        "h_mode": "Count (N)",
        "h_count": 3,
        "h_hole_diameter_mm": 8,
    },
}
```

---

*End of mounting_system_guide.md*
