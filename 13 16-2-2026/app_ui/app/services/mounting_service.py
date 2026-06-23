from __future__ import annotations

from dataclasses import dataclass

from panels import MountingSpec


MOUNTING_VALUE_EPSILON_MM = 0.001


@dataclass(frozen=True)
class MountingValueAdvice:
    valid: bool
    nearest_value_mm: float
    reason: str = ""

_CORNER_MAP = {
    "Top Center (Safe)":    "top_center",
    "Bottom Center (Safe)": "bottom_center",
    "Left Center (Safe)":   "left_center",
    "Right Center (Safe)":  "right_center",
    "Near Features (Safe)": "near_features",
    "Top Left":    "top_left",
    "Top Right":   "top_right",
    "Bottom Left": "bottom_left",
    "Bottom Right": "bottom_right",
}


def _text_to_feature_key(text: str) -> str:
    t = text.strip().lower()
    if t == "none":
        return "none"
    if t.startswith("hole"):
        return "hole"
    if t.startswith("slot"):
        return "slot"
    if t.startswith("tab"):
        return "tab"
    if "l-shape" in t or t == "l_slot":
        return "l_slot"
    return "none"


def _positive_floor_mm() -> float:
    return MOUNTING_VALUE_EPSILON_MM


def evaluate_mounting_value(
    rule: str,
    value_mm: float,
    *,
    peers_mm: dict[str, float] | None = None,
) -> MountingValueAdvice:
    peers_mm = peers_mm or {}

    if rule == "non_negative":
        if value_mm >= 0:
            return MountingValueAdvice(True, value_mm)
        return MountingValueAdvice(False, 0.0, "must be 0 or greater")

    if rule == "positive":
        if value_mm > 0:
            return MountingValueAdvice(True, value_mm)
        return MountingValueAdvice(False, _positive_floor_mm(), "must be greater than 0")

    if rule == "positive_int":
        nearest = max(1, int(round(value_mm)))
        if value_mm > 0 and abs(value_mm - nearest) < 1e-9:
            return MountingValueAdvice(True, float(nearest))
        return MountingValueAdvice(False, float(nearest), "must be a whole number greater than 0")

    if rule == "slot_width":
        length_mm = float(peers_mm.get("length", 0.0))
        if value_mm <= 0:
            return MountingValueAdvice(False, _positive_floor_mm(), "must be greater than 0")
        if length_mm > 0 and value_mm > length_mm:
            return MountingValueAdvice(
                False,
                length_mm,
                "must be less than or equal to slot length",
            )
        return MountingValueAdvice(True, value_mm)

    if rule == "slot_length":
        width_mm = float(peers_mm.get("width", 0.0))
        min_ok = max(_positive_floor_mm(), width_mm)
        if value_mm <= 0:
            return MountingValueAdvice(False, min_ok, "must be greater than 0")
        if width_mm > 0 and value_mm < width_mm:
            return MountingValueAdvice(
                False,
                width_mm,
                "must be greater than or equal to slot width",
            )
        return MountingValueAdvice(True, value_mm)

    if rule == "l_slot_length":
        track_mm = float(peers_mm.get("track", 0.0))
        min_ok = max(_positive_floor_mm(), track_mm + MOUNTING_VALUE_EPSILON_MM)
        if value_mm <= 0:
            return MountingValueAdvice(False, min_ok, "must be greater than 0")
        if track_mm > 0 and value_mm <= track_mm:
            return MountingValueAdvice(
                False,
                min_ok,
                "must be greater than track width",
            )
        return MountingValueAdvice(True, value_mm)

    if rule == "l_slot_width":
        track_mm = float(peers_mm.get("track", 0.0))
        min_ok = max(_positive_floor_mm(), track_mm + MOUNTING_VALUE_EPSILON_MM)
        if value_mm <= 0:
            return MountingValueAdvice(False, min_ok, "must be greater than 0")
        if track_mm > 0 and value_mm <= track_mm:
            return MountingValueAdvice(
                False,
                min_ok,
                "must be greater than track width",
            )
        return MountingValueAdvice(True, value_mm)

    if rule == "l_slot_track":
        length_mm = float(peers_mm.get("length", 0.0))
        width_mm = float(peers_mm.get("width", 0.0))
        smaller_mm = min(v for v in (length_mm, width_mm) if v > 0) if (length_mm > 0 or width_mm > 0) else 0.0
        max_ok = max(_positive_floor_mm(), smaller_mm - MOUNTING_VALUE_EPSILON_MM)
        if value_mm <= 0:
            return MountingValueAdvice(False, _positive_floor_mm(), "must be greater than 0")
        if smaller_mm > 0 and value_mm >= smaller_mm:
            return MountingValueAdvice(
                False,
                max_ok,
                "must be less than both L-Length and L-Width",
            )
        return MountingValueAdvice(True, value_mm)

    raise ValueError(f"Unknown mounting validation rule: {rule}")


def _populate_axis(
    spec: MountingSpec,
    prefix: str,        # "v_" or "h_"
    feature_key: str,
    pages: dict,        # the full feature-pages dict for this axis
    mode_combo,
    pitch_edit,
    count_edit,
    app,
) -> None:
    """Populate all v_* (or h_*) fields on spec for one axis group."""

    setattr(spec, f"{prefix}feature_key",  feature_key)
    setattr(spec, f"{prefix}holes_enabled",  feature_key == "hole")
    setattr(spec, f"{prefix}slots_enabled",  feature_key == "slot")
    setattr(spec, f"{prefix}tabs_enabled",   feature_key == "tab")
    setattr(spec, f"{prefix}l_slot_enabled", feature_key == "l_slot")

    # ── Placement mode ───────────────────────────────────────────────────────
    mode_text = mode_combo.currentText()
    if "Count" in mode_text:
        setattr(spec, f"{prefix}placement_mode", "count")
        count_val = app._f(count_edit, f"Mounting count ({prefix[:-1]} axis)")
        count_int = int(round(count_val))
        if count_int <= 0:
            raise ValueError(f"Mounting count ({prefix[:-1]} axis) must be greater than 0.")
        setattr(spec, f"{prefix}count_n", count_int)
    else:
        setattr(spec, f"{prefix}placement_mode", "pitch")
        pitch_mm = app._f(pitch_edit, f"Mounting pitch ({prefix[:-1]} axis, mm)")
        if pitch_mm <= 0:
            raise ValueError(f"Mounting pitch ({prefix[:-1]} axis) must be greater than 0.")
        setattr(spec, f"{prefix}pitch_m", pitch_mm / 1000.0)

    if feature_key == "none":
        return  # Dimension fields don't matter when the axis is disabled.

    # ── Feature dimensions ───────────────────────────────────────────────────
    page = pages.get(feature_key, {})

    if feature_key == "hole":
        hole_mm = app._f(page["hole_diameter_edit"], f"Hole diameter ({prefix[:-1]} axis, mm)")
        if hole_mm <= 0:
            raise ValueError("Hole diameter must be greater than 0.")
        setattr(spec, f"{prefix}hole_diameter_m", hole_mm / 1000.0)

    elif feature_key == "slot":
        slot_w_mm = app._f(page["slot_width_edit"],  f"Slot width ({prefix[:-1]} axis, mm)")
        slot_l_mm = app._f(page["slot_length_edit"], f"Slot length ({prefix[:-1]} axis, mm)")
        if slot_w_mm <= 0 or slot_l_mm <= 0:
            raise ValueError("Slot width/length must be greater than 0.")
        if slot_l_mm < slot_w_mm:
            raise ValueError("Slot length must be greater than or equal to slot width.")
        setattr(spec, f"{prefix}slot_width_m",  slot_w_mm / 1000.0)
        setattr(spec, f"{prefix}slot_length_m", slot_l_mm / 1000.0)

    elif feature_key == "l_slot":
        l_len_mm = app._f(page["l_slot_length_edit"], f"L-Slot length ({prefix[:-1]} axis, mm)")
        l_wid_mm = app._f(page["l_slot_width_edit"],  f"L-Slot width ({prefix[:-1]} axis, mm)")
        l_trk_mm = app._f(page["l_slot_track_edit"],  f"L-Slot track width ({prefix[:-1]} axis, mm)")
        if l_len_mm <= 0 or l_wid_mm <= 0 or l_trk_mm <= 0:
            raise ValueError("L-Slot dimensions must be greater than 0.")
        if l_trk_mm >= l_len_mm or l_trk_mm >= l_wid_mm:
            raise ValueError("Track width must be less than both L-Length and L-Width.")
        setattr(spec, f"{prefix}l_slot_length_m", l_len_mm / 1000.0)
        setattr(spec, f"{prefix}l_slot_width_m",  l_wid_mm / 1000.0)
        setattr(spec, f"{prefix}l_slot_track_m",  l_trk_mm / 1000.0)

    elif feature_key == "tab":
        tab_w_mm    = app._f(page["tab_width_edit"],  f"Tab width ({prefix[:-1]} axis, mm)")
        tab_h_mm    = app._f(page["tab_height_edit"], f"Tab height ({prefix[:-1]} axis, mm)")
        tab_inset_mm = app._f(page["tab_inset_edit"], f"Tab inset ({prefix[:-1]} axis, mm)")
        if tab_w_mm <= 0 or tab_h_mm <= 0:
            raise ValueError("Tab width/height must be greater than 0.")
        if tab_inset_mm < 0:
            raise ValueError("Tab inset must be 0 or greater.")
        setattr(spec, f"{prefix}tab_width_m",  tab_w_mm     / 1000.0)
        setattr(spec, f"{prefix}tab_height_m", tab_h_mm     / 1000.0)
        setattr(spec, f"{prefix}tab_inset_m",  tab_inset_mm / 1000.0)


def build_mounting_spec_from_ui(app) -> MountingSpec:
    spec = MountingSpec(enabled=app.mount_enable_checkbox.isChecked())
    if not spec.enabled:
        return spec

    # ── Global edge clearances (4 independent sides, mm → m) ────────────────
    for attr, field in (
        ("ec_top_edit",    "edge_clear_top_m"),
        ("ec_bottom_edit", "edge_clear_bottom_m"),
        ("ec_left_edit",   "edge_clear_left_m"),
        ("ec_right_edit",  "edge_clear_right_m"),
    ):
        widget = getattr(app, attr, None)
        if widget is not None:
            ec_mm = app._f(widget, f"Edge clearance ({attr})")
            if ec_mm < 0:
                raise ValueError("Edge clearance values must be 0 or greater.")
            setattr(spec, field, ec_mm / 1000.0)

    # ── Shared settings ──────────────────────────────────────────────────────
    spec.reference   = app.mount_reference_combo.currentText()
    spec.side_left   = app.mount_side_left.isChecked()
    spec.side_right  = app.mount_side_right.isChecked()
    spec.side_top    = app.mount_side_top.isChecked()
    spec.side_bottom = app.mount_side_bottom.isChecked()

    keepout_mm = app._f(app.mount_corner_keepout_edit, "Mounting corner keepout (mm)")
    if keepout_mm < 0:
        raise ValueError("Mounting corner keepout must be 0 or greater.")
    spec.corner_keepout_m = keepout_mm / 1000.0

    spec.edge_offset_auto = app.mount_edge_offset_auto_checkbox.isChecked()
    if not spec.edge_offset_auto:
        offset_mm = app._f(app.mount_edge_offset_edit, "Mounting edge offset (mm)")
        if offset_mm < 0:
            raise ValueError("Mounting edge offset must be 0 or greater.")
        spec.edge_offset_m = offset_mm / 1000.0

    spec.export_mount_layer = app.mount_export_mount_checkbox.isChecked()
    spec.export_mark_layer  = app.mount_export_mark_checkbox.isChecked()
    spec.numbering_enabled  = app.mount_numbering_checkbox.isChecked()
    spec.numbering_corner   = _CORNER_MAP.get(
        app.mount_numbering_corner_combo.currentText(), "top_center"
    )  # type: ignore
    if spec.numbering_enabled:
        text_size_mm = app._f(app.mount_numbering_text_size_edit, "Mounting text size (mm)")
        if text_size_mm <= 0:
            raise ValueError("Mounting text size must be greater than 0.")
        spec.numbering_text_size_m = text_size_mm / 1000.0

    # ── Vertical axis (Left / Right) ─────────────────────────────────────────
    v_key = _text_to_feature_key(app.mount_v_feature_combo.currentText())
    _populate_axis(
        spec, "v_", v_key,
        app.mount_v_feature_pages,
        app.mount_v_mode_combo,
        app.mount_v_pitch_edit,
        app.mount_v_count_edit,
        app,
    )

    # ── Horizontal axis (Top / Bottom) ────────────────────────────────────────
    h_key = _text_to_feature_key(app.mount_h_feature_combo.currentText())
    _populate_axis(
        spec, "h_", h_key,
        app.mount_h_feature_pages,
        app.mount_h_mode_combo,
        app.mount_h_pitch_edit,
        app.mount_h_count_edit,
        app,
    )

    return spec
