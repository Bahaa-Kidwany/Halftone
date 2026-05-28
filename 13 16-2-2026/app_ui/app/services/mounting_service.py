from __future__ import annotations

from panels import MountingSpec


def build_mounting_spec_from_ui(app) -> MountingSpec:
    spec = MountingSpec(enabled=app.mount_enable_checkbox.isChecked())
    if not spec.enabled:
        return spec

    # ── Global edge clearances (4 independent sides, mm → m) ──────────────
    for attr, field in (
        ("ec_top_edit",    "edge_clear_top_m"),
        ("ec_bottom_edit", "edge_clear_bottom_m"),
        ("ec_left_edit",   "edge_clear_left_m"),
        ("ec_right_edit",  "edge_clear_right_m"),
    ):
        widget = getattr(app, attr, None)
        if widget is not None:
            ec_mm = app._f(widget, f"Edge clearance {attr}")
            if ec_mm < 0:
                raise ValueError("Edge clearance values must be 0 or greater.")
            setattr(spec, field, ec_mm / 1000.0)

    feature_key = app._current_mount_feature_key()
    page = app.mount_feature_pages[feature_key]

    spec.reference = page["reference_combo"].currentText()  # type: ignore
    spec.side_left = page["side_left"].isChecked()  # type: ignore
    spec.side_right = page["side_right"].isChecked()  # type: ignore
    spec.side_top = page["side_top"].isChecked()  # type: ignore
    spec.side_bottom = page["side_bottom"].isChecked()  # type: ignore

    mode_text = page["mode_combo"].currentText()  # type: ignore
    if "Count" in mode_text:
        spec.placement_mode = "count"
        count_value = app._f(page["count_edit"], "Mounting count")
        spec.count_n = int(round(count_value))
        if spec.count_n <= 0:
            raise ValueError("Mounting count must be greater than 0.")
    else:
        spec.placement_mode = "pitch"
        pitch_mm = app._f(page["pitch_edit"], "Mounting pitch (mm)")
        if pitch_mm <= 0:
            raise ValueError("Mounting pitch must be greater than 0.")
        spec.pitch_m = pitch_mm / 1000.0

    corner_keepout_mm = app._f(page["corner_keepout_edit"], "Mounting corner keepout (mm)")
    if corner_keepout_mm < 0:
        raise ValueError("Mounting corner keepout must be 0 or greater.")
    spec.corner_keepout_m = corner_keepout_mm / 1000.0

    spec.edge_offset_auto = page["edge_offset_auto_checkbox"].isChecked()  # type: ignore
    if not spec.edge_offset_auto:
        edge_offset_mm = app._f(page["edge_offset_edit"], "Mounting edge offset (mm)")
        if edge_offset_mm < 0:
            raise ValueError("Mounting edge offset must be 0 or greater.")
        spec.edge_offset_m = edge_offset_mm / 1000.0

    spec.holes_enabled = feature_key == "hole"
    spec.slots_enabled = feature_key == "slot"
    spec.tabs_enabled  = feature_key == "tab"
    spec.l_slot_enabled = feature_key == "l_slot"

    if spec.holes_enabled:
        hole_mm = app._f(page["hole_diameter_edit"], "Hole diameter (mm)")
        if hole_mm <= 0:
            raise ValueError("Hole diameter must be greater than 0.")
        spec.hole_diameter_m = hole_mm / 1000.0
    elif spec.slots_enabled:
        slot_w_mm = app._f(page["slot_width_edit"], "Slot width (mm)")
        slot_l_mm = app._f(page["slot_length_edit"], "Slot length (mm)")
        if slot_w_mm <= 0 or slot_l_mm <= 0:
            raise ValueError("Slot width/length must be greater than 0.")
        if slot_l_mm < slot_w_mm:
            raise ValueError("Slot length must be greater than or equal to slot width.")
        spec.slot_width_m = slot_w_mm / 1000.0
        spec.slot_length_m = slot_l_mm / 1000.0
    elif spec.l_slot_enabled:
        l_len_mm = app._f(page["l_slot_length_edit"], "L-Slot length (mm)")
        l_wid_mm = app._f(page["l_slot_width_edit"],  "L-Slot width (mm)")
        l_trk_mm = app._f(page["l_slot_track_edit"],  "L-Slot track width (mm)")
        if l_len_mm <= 0 or l_wid_mm <= 0 or l_trk_mm <= 0:
            raise ValueError("L-Slot dimensions must be greater than 0.")
        if l_trk_mm >= l_len_mm or l_trk_mm >= l_wid_mm:
            raise ValueError("Track width must be less than both L-Length and L-Width.")
        spec.l_slot_length_m = l_len_mm / 1000.0
        spec.l_slot_width_m  = l_wid_mm / 1000.0
        spec.l_slot_track_m  = l_trk_mm / 1000.0
    else:
        tab_w_mm = app._f(page["tab_width_edit"], "Tab width (mm)")
        tab_h_mm = app._f(page["tab_height_edit"], "Tab height (mm)")
        tab_inset_mm = app._f(page["tab_inset_edit"], "Tab inset (mm)")
        if tab_w_mm <= 0 or tab_h_mm <= 0:
            raise ValueError("Tab width/height must be greater than 0.")
        if tab_inset_mm < 0:
            raise ValueError("Tab inset must be 0 or greater.")
        spec.tab_width_m = tab_w_mm / 1000.0
        spec.tab_height_m = tab_h_mm / 1000.0
        spec.tab_inset_m = tab_inset_mm / 1000.0

    spec.export_mount_layer = page["export_mount_checkbox"].isChecked()  # type: ignore
    spec.export_mark_layer = page["export_mark_checkbox"].isChecked()  # type: ignore
    spec.numbering_enabled = page["numbering_checkbox"].isChecked()  # type: ignore

    corner_map = {
        "Top Center (Safe)": "top_center",
        "Bottom Center (Safe)": "bottom_center",
        "Left Center (Safe)": "left_center",
        "Right Center (Safe)": "right_center",
        "Near Features (Safe)": "near_features",
        "Top Left": "top_left",
        "Top Right": "top_right",
        "Bottom Left": "bottom_left",
        "Bottom Right": "bottom_right",
    }
    spec.numbering_corner = corner_map.get(
        page["numbering_corner_combo"].currentText(),  # type: ignore
        "top_center",
    )  # type: ignore
    if spec.numbering_enabled:
        text_size_mm = app._f(page["numbering_text_size_edit"], "Mounting text size (mm)")
        if text_size_mm <= 0:
            raise ValueError("Mounting text size must be greater than 0.")
        spec.numbering_text_size_m = text_size_mm / 1000.0

    return spec

