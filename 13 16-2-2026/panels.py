from dataclasses import dataclass, field
from typing import Dict, List, Literal, Optional


@dataclass
class PanelSize:
    width_m: float
    height_m: float


@dataclass
class Flange:
    left_m: float
    right_m: float
    top_m: float
    bottom_m: float


@dataclass
class RectM:
    x_m: float
    y_m: float
    w_m: float
    h_m: float

    def contains_point(self, x_m: float, y_m: float) -> bool:
        return (
            self.x_m <= x_m <= self.x_m + self.w_m
            and self.y_m <= y_m <= self.y_m + self.h_m
        )


@dataclass
class HalftoneShape:
    x_m: float
    y_m: float
    size_m: float
    shape_type: str


MountReference = Literal["FLANGE", "GROSS", "NET"]
MountPlacementMode = Literal["pitch", "count"]
MountFeatureType = Literal["hole", "slot", "tab", "l_slot"]
MountSide = Literal["left", "right", "top", "bottom"]
MountCorner = Literal[
    "top_left",
    "top_right",
    "bottom_left",
    "bottom_right",
    "top_center",
    "right_center",
    "bottom_center",
    "left_center",
    "near_features",
]


@dataclass
class MountFeature:
    feature_type: MountFeatureType
    side: MountSide
    cx_m: float
    cy_m: float
    diameter_m: float = 0.0
    slot_w_m: float = 0.0
    slot_l_m: float = 0.0
    tab_w_m: float = 0.0
    tab_h_m: float = 0.0
    tab_inset_m: float = 0.0
    l_length_m: float = 0.0
    l_width_m: float = 0.0
    l_track_m: float = 0.0


@dataclass
class MountMark:
    text: str
    x_m: float
    y_m: float
    text_size_m: float


@dataclass
class MountingSpec:
    """
    Dual-axis mounting specification (all lengths in meters).

    Global settings (shared by both axis groups):
      enabled, reference, corner_keepout_m, edge_offset_*, edge_clear_*,
      side_*, export_*, numbering_*

    Per-axis settings – Vertical group (left / right edges):  v_*
    Per-axis settings – Horizontal group (top / bottom edges): h_*

    The legacy single-axis fields are kept with safe defaults for backward
    compatibility with any saved-state files; they are no longer used by
    the geometry engine.
    """

    # ── Global ──────────────────────────────────────────────────────────────
    enabled: bool = False
    reference: MountReference = "FLANGE"
    side_left: bool = True
    side_right: bool = True
    side_top: bool = True
    side_bottom: bool = True
    corner_keepout_m: float = 0.03
    edge_clear_top_m: float = 0.0
    edge_clear_bottom_m: float = 0.0
    edge_clear_left_m: float = 0.0
    edge_clear_right_m: float = 0.0
    edge_offset_m: float = 0.0
    edge_offset_auto: bool = True
    export_mount_layer: bool = True
    export_mark_layer: bool = False
    numbering_enabled: bool = False
    numbering_corner: MountCorner = "top_center"
    numbering_text_size_m: float = 0.006

    # ── Vertical axis: Left / Right edges ───────────────────────────────────
    v_feature_key: str = "none"
    v_holes_enabled: bool = False
    v_slots_enabled: bool = False
    v_tabs_enabled: bool = False
    v_l_slot_enabled: bool = False
    v_placement_mode: MountPlacementMode = "pitch"
    v_pitch_m: float = 0.30
    v_count_n: int = 4
    v_hole_diameter_m: float = 0.008
    v_slot_width_m: float = 0.006
    v_slot_length_m: float = 0.016
    v_tab_width_m: float = 0.012
    v_tab_height_m: float = 0.006
    v_tab_inset_m: float = 0.0
    v_l_slot_length_m: float = 0.020
    v_l_slot_width_m: float = 0.012
    v_l_slot_track_m: float = 0.006

    # ── Horizontal axis: Top / Bottom edges ─────────────────────────────────
    h_feature_key: str = "none"
    h_holes_enabled: bool = False
    h_slots_enabled: bool = False
    h_tabs_enabled: bool = False
    h_l_slot_enabled: bool = False
    h_placement_mode: MountPlacementMode = "pitch"
    h_pitch_m: float = 0.30
    h_count_n: int = 4
    h_hole_diameter_m: float = 0.008
    h_slot_width_m: float = 0.006
    h_slot_length_m: float = 0.016
    h_tab_width_m: float = 0.012
    h_tab_height_m: float = 0.006
    h_tab_inset_m: float = 0.0
    h_l_slot_length_m: float = 0.020
    h_l_slot_width_m: float = 0.012
    h_l_slot_track_m: float = 0.006

    # ── Legacy single-axis fields (kept for saved-state backward compat only) ──
    holes_enabled: bool = False
    slots_enabled: bool = False
    tabs_enabled: bool = False
    l_slot_enabled: bool = False
    placement_mode: MountPlacementMode = "pitch"
    pitch_m: float = 0.30
    count_n: int = 4
    hole_diameter_m: float = 0.008
    slot_width_m: float = 0.006
    slot_length_m: float = 0.016
    tab_width_m: float = 0.012
    tab_height_m: float = 0.006
    tab_inset_m: float = 0.0
    l_slot_length_m: float = 0.020
    l_slot_width_m: float = 0.012
    l_slot_track_m: float = 0.006


@dataclass
class PanelData:
    row: int
    col: int
    gross_rect: RectM
    net_rect: RectM
    shapes: List[HalftoneShape]
    mount_features: List[MountFeature] = field(default_factory=list)
    mount_mark: Optional[MountMark] = None


@dataclass
class PanelGrid:
    rows: int
    cols: int
    panel_size_gross_m: PanelSize
    is_non_uniform: bool = False
    custom_col_widths: List[float] = field(default_factory=list)
    custom_row_heights: List[float] = field(default_factory=list)


def compute_panel_grid_symmetry(
    facade_w_m: float,
    facade_h_m: float,
    std_panel_w_m: float,
    std_panel_h_m: float,
    flange_m: float = 0.0,
) -> PanelGrid:
    net_w_m = std_panel_w_m - 2.0 * flange_m
    net_h_m = std_panel_h_m - 2.0 * flange_m

    cols = max(1, int(facade_w_m // net_w_m))
    rows = max(1, int(facade_h_m // net_h_m))

    return PanelGrid(
        rows=rows,
        cols=cols,
        panel_size_gross_m=PanelSize(net_w_m, net_h_m),
    )


def compute_panel_grid_symmetry_custom(
    facade_w_m: float,
    facade_h_m: float,
    std_panel_w_m: float,
    std_panel_h_m: float,
    flange_m: float,
) -> PanelGrid:
    import math
    max_flange_m = max(0.0, min(std_panel_w_m, std_panel_h_m) / 2.0 - 0.001)
    clamped_flange_m = min(flange_m, max_flange_m)

    max_net_w = std_panel_w_m - 2.0 * clamped_flange_m
    max_net_h = std_panel_h_m - 2.0 * clamped_flange_m

    cols = max(1, math.ceil(facade_w_m / max_net_w))
    rows = max(1, math.ceil(facade_h_m / max_net_h))

    real_panel_w_m = facade_w_m / cols
    real_panel_h_m = facade_h_m / rows

    return PanelGrid(
        rows=rows,
        cols=cols,
        panel_size_gross_m=PanelSize(real_panel_w_m, real_panel_h_m),
    )


def compute_panel_grid_material_saving(
    facade_w_m: float,
    facade_h_m: float,
    std_panel_w_m: float,
    std_panel_h_m: float,
    flange_m: float = 0.0,
) -> PanelGrid:
    std_net_w = std_panel_w_m - 2.0 * flange_m
    std_net_h = std_panel_h_m - 2.0 * flange_m

    # Width columns
    num_std_cols = int(facade_w_m // std_net_w)
    remaining_w = facade_w_m - num_std_cols * std_net_w
    if remaining_w > 1e-6:
        col_widths = [std_net_w] * num_std_cols + [remaining_w]
    else:
        col_widths = [std_net_w] * num_std_cols

    if not col_widths:
        col_widths = [facade_w_m]

    # Height rows
    num_std_rows = int(facade_h_m // std_net_h)
    remaining_h = facade_h_m - num_std_rows * std_net_h
    if remaining_h > 1e-6:
        row_heights = [std_net_h] * num_std_rows + [remaining_h]
    else:
        row_heights = [std_net_h] * num_std_rows

    if not row_heights:
        row_heights = [facade_h_m]

    cols = len(col_widths)
    rows = len(row_heights)

    grid = PanelGrid(
        rows=rows,
        cols=cols,
        panel_size_gross_m=PanelSize(std_panel_w_m, std_panel_h_m),
        is_non_uniform=True,
        custom_col_widths=col_widths,
        custom_row_heights=row_heights,
    )
    return grid


def generate_panels_rects(
    grid: PanelGrid,
    facade_w_m: float,
    facade_h_m: float,
    flange: Flange,
) -> List[PanelData]:
    """
    Build panel rectangles from the facade footprint.

    The grid size is the exact facade division size. The net rectangle is the
    exact facade-facing panel area, while the gross rectangle expands outward by
    the flange on each side.
    """
    panels: List[PanelData] = []

    if getattr(grid, "is_non_uniform", False):
        col_widths = grid.custom_col_widths
        row_heights = grid.custom_row_heights
    else:
        pw = grid.panel_size_gross_m.width_m
        ph = grid.panel_size_gross_m.height_m
        col_widths = [pw] * grid.cols
        row_heights = [ph] * grid.rows

    # Calculate cumulative coordinates
    cum_x = [0.0]
    for w in col_widths:
        cum_x.append(cum_x[-1] + w)

    cum_y = [0.0]
    for h in row_heights:
        cum_y.append(cum_y[-1] + h)

    for r in range(grid.rows):
        for c in range(grid.cols):
            net_x = cum_x[c]
            net_y = cum_y[r]
            net_w = col_widths[c]
            net_h = row_heights[r]
            net_rect = RectM(net_x, net_y, net_w, net_h)

            gross_x = net_x - flange.left_m
            gross_y = net_y - flange.top_m
            gross_w = max(0.0, net_w + flange.left_m + flange.right_m)
            gross_h = max(0.0, net_h + flange.top_m + flange.bottom_m)
            gross_rect = RectM(gross_x, gross_y, gross_w, gross_h)

            panels.append(
                PanelData(
                    row=r,
                    col=c,
                    gross_rect=gross_rect,
                    net_rect=net_rect,
                    shapes=[],
                )
            )

    return panels


def panel_outer_relief_profile_local(panel: PanelData) -> List[tuple[float, float]]:
    """
    Outer cut profile in panel-local coordinates (origin at gross_rect top-left).
    Corner relief dimensions follow the flange depths derived from gross/net rectangles.
    """

    g = panel.gross_rect
    n = panel.net_rect
    w = max(0.0, g.w_m)
    h = max(0.0, g.h_m)

    left = max(0.0, min(w, n.x_m - g.x_m))
    right = max(0.0, min(w, (g.x_m + g.w_m) - (n.x_m + n.w_m)))
    top = max(0.0, min(h, n.y_m - g.y_m))
    bottom = max(0.0, min(h, (g.y_m + g.h_m) - (n.y_m + n.h_m)))

    x_l = left
    x_r = w - right
    y_t = top
    y_b = h - bottom

    if x_l > x_r:
        xm = w * 0.5
        x_l = xm
        x_r = xm
    if y_t > y_b:
        ym = h * 0.5
        y_t = ym
        y_b = ym

    raw: List[tuple[float, float]] = [
        (x_l, 0.0),
        (x_r, 0.0),
        (x_r, y_t),
        (w, y_t),
        (w, y_b),
        (x_r, y_b),
        (x_r, h),
        (x_l, h),
        (x_l, y_b),
        (0.0, y_b),
        (0.0, y_t),
        (x_l, y_t),
        (x_l, 0.0),
    ]

    pts: List[tuple[float, float]] = []
    for p in raw:
        if not pts or abs(p[0] - pts[-1][0]) > 1e-9 or abs(p[1] - pts[-1][1]) > 1e-9:
            pts.append(p)

    if len(pts) < 4:
        return [(0.0, 0.0), (w, 0.0), (w, h), (0.0, h), (0.0, 0.0)]
    if abs(pts[0][0] - pts[-1][0]) > 1e-9 or abs(pts[0][1] - pts[-1][1]) > 1e-9:
        pts.append(pts[0])
    return pts


def _append_warning(warnings: List[str], msg: str, limit: int = 120) -> None:
    if len(warnings) < limit:
        warnings.append(msg)


def _side_flange_depth(panel: PanelData, side: MountSide) -> float:
    gross = panel.gross_rect
    net = panel.net_rect

    if side == "left":
        return max(0.0, net.x_m - gross.x_m)
    if side == "right":
        return max(0.0, (gross.x_m + gross.w_m) - (net.x_m + net.w_m))
    if side == "top":
        return max(0.0, net.y_m - gross.y_m)
    return max(0.0, (gross.y_m + gross.h_m) - (net.y_m + net.h_m))


def _selected_sides(spec: MountingSpec) -> List[MountSide]:
    sides: List[MountSide] = []
    if spec.side_left:
        sides.append("left")
    if spec.side_right:
        sides.append("right")
    if spec.side_top:
        sides.append("top")
    if spec.side_bottom:
        sides.append("bottom")
    return sides


def _reference_rect(panel: PanelData, spec: MountingSpec) -> RectM:
    if spec.reference == "NET":
        return panel.net_rect
    # FLANGE and GROSS use gross boundaries for tangential layout;
    # final containment is still checked against flange-only constraints.
    return panel.gross_rect


def _center_positions(
    start_m: float,
    end_m: float,
    half_extent_m: float,
    placement_mode: MountPlacementMode,
    pitch_m: float,
    count_n: int,
) -> List[float]:
    lo = start_m + half_extent_m
    hi = end_m - half_extent_m
    if hi < lo:
        return []

    if placement_mode == "count":
        n = max(1, int(count_n))
        if n == 1:
            return [(lo + hi) * 0.5]
        step = (hi - lo) / float(n - 1)
        return [lo + i * step for i in range(n)]

    p = max(1e-6, float(pitch_m))
    out: List[float] = []
    cur = lo
    while cur <= hi + 1e-9 and len(out) < 10000:
        out.append(cur)
        cur += p
    if not out:
        out = [(lo + hi) * 0.5]
    return out


def _feature_bbox(feature: MountFeature) -> tuple[float, float, float, float]:
    if feature.feature_type == "hole":
        r = feature.diameter_m * 0.5
        return (
            feature.cx_m - r,
            feature.cy_m - r,
            feature.cx_m + r,
            feature.cy_m + r,
        )

    if feature.feature_type == "slot":
        if feature.side in ("top", "bottom"):
            hx = feature.slot_l_m * 0.5
            hy = feature.slot_w_m * 0.5
        else:
            hx = feature.slot_w_m * 0.5
            hy = feature.slot_l_m * 0.5
        return (
            feature.cx_m - hx,
            feature.cy_m - hy,
            feature.cx_m + hx,
            feature.cy_m + hy,
        )

    if feature.feature_type == "l_slot":
        # Bounding box is always l_length × l_width; axes swap for left/right sides.
        if feature.side in ("top", "bottom"):
            hx = feature.l_length_m * 0.5
            hy = feature.l_width_m * 0.5
        else:
            hx = feature.l_width_m * 0.5
            hy = feature.l_length_m * 0.5
        return (
            feature.cx_m - hx,
            feature.cy_m - hy,
            feature.cx_m + hx,
            feature.cy_m + hy,
        )

    # tab
    if feature.side in ("top", "bottom"):
        hx = feature.tab_w_m * 0.5
        hy = feature.tab_h_m * 0.5
    else:
        hx = feature.tab_h_m * 0.5
        hy = feature.tab_w_m * 0.5
    return (
        feature.cx_m - hx,
        feature.cy_m - hy,
        feature.cx_m + hx,
        feature.cy_m + hy,
    )


def _bbox_inside_rect(b: tuple[float, float, float, float], r: RectM) -> bool:
    x0, y0, x1, y1 = b
    rx0 = r.x_m
    ry0 = r.y_m
    rx1 = r.x_m + r.w_m
    ry1 = r.y_m + r.h_m
    return x0 >= rx0 - 1e-9 and y0 >= ry0 - 1e-9 and x1 <= rx1 + 1e-9 and y1 <= ry1 + 1e-9


def _bbox_intersects_rect(b: tuple[float, float, float, float], r: RectM) -> bool:
    x0, y0, x1, y1 = b
    rx0 = r.x_m
    ry0 = r.y_m
    rx1 = r.x_m + r.w_m
    ry1 = r.y_m + r.h_m
    return not (x1 <= rx0 + 1e-9 or x0 >= rx1 - 1e-9 or y1 <= ry0 + 1e-9 or y0 >= ry1 - 1e-9)


def _feature_inside_flange(panel: PanelData, feature: MountFeature) -> bool:
    bbox = _feature_bbox(feature)
    inside_gross = _bbox_inside_rect(bbox, panel.gross_rect)
    intersects_net = _bbox_intersects_rect(bbox, panel.net_rect)
    return inside_gross and not intersects_net


def _point_in_flange(panel: PanelData, x_m: float, y_m: float) -> bool:
    in_gross = panel.gross_rect.contains_point(x_m, y_m)
    in_net = panel.net_rect.contains_point(x_m, y_m)
    return in_gross and not in_net


def _normal_distance_m(
    depth_m: float,
    normal_size_m: float,
    spec: MountingSpec,
    extra_inset_m: float = 0.0,
) -> Optional[float]:
    if depth_m <= 0 or normal_size_m <= 0:
        return None

    if spec.edge_offset_auto:
        dist = (depth_m - normal_size_m) * 0.5 + max(0.0, extra_inset_m)
    else:
        dist = max(0.0, spec.edge_offset_m) + max(0.0, extra_inset_m) + normal_size_m * 0.5

    if dist - normal_size_m * 0.5 < -1e-9:
        return None
    if dist + normal_size_m * 0.5 > depth_m + 1e-9:
        return None
    return dist


def _center_from_side(
    panel: PanelData,
    side: MountSide,
    tangential_pos_m: float,
    normal_distance_m: float,
) -> tuple[float, float]:
    g = panel.gross_rect
    if side == "left":
        return g.x_m + normal_distance_m, tangential_pos_m
    if side == "right":
        return g.x_m + g.w_m - normal_distance_m, tangential_pos_m
    if side == "top":
        return tangential_pos_m, g.y_m + normal_distance_m
    return tangential_pos_m, g.y_m + g.h_m - normal_distance_m


def _side_span(panel: PanelData, side: MountSide, spec: MountingSpec) -> tuple[float, float]:
    """Return the (start, end) tangential span for feature placement on a given side.

    Edge clearances are subtracted from the gross/net boundary so that features
    are distributed only within the Net Distribution Zone:
      - top/bottom sides: clearances are applied on the left and right ends of the run.
      - left/right sides: clearances are applied on the top and bottom ends of the run.
    """
    ref = _reference_rect(panel, spec)
    k = max(0.0, spec.corner_keepout_m)

    if side in ("left", "right"):
        # tangential axis = Y; clear the top and bottom ends of the run
        ec_start = max(0.0, spec.edge_clear_top_m)
        ec_end = max(0.0, spec.edge_clear_bottom_m)
        return ref.y_m + ec_start + k, ref.y_m + ref.h_m - ec_end - k
    else:  # "top" or "bottom"
        # tangential axis = X; clear the left and right ends of the run
        ec_start = max(0.0, spec.edge_clear_left_m)
        ec_end = max(0.0, spec.edge_clear_right_m)
        return ref.x_m + ec_start + k, ref.x_m + ref.w_m - ec_end - k


def _add_feature_for_side(
    panel: PanelData,
    spec: MountingSpec,
    side: MountSide,
    warnings: List[str],
) -> None:
    """Place mounting features on one side using the correct axis group.

    Left / right sides use the spec.v_* (vertical axis) fields.
    Top  / bottom sides use the spec.h_* (horizontal axis) fields.
    """
    depth_m = _side_flange_depth(panel, side)
    if depth_m <= 0:
        _append_warning(warnings, f"Panel r{panel.row+1} c{panel.col+1}: side {side} has no flange depth.")
        return

    span_start, span_end = _side_span(panel, side, spec)
    if span_end <= span_start:
        _append_warning(
            warnings,
            f"Panel r{panel.row+1} c{panel.col+1}: side {side} span invalid after keepout.",
        )
        return

    # ── Pick axis-specific parameters based on side ─────────────────────────────
    if side in ("left", "right"):
        p_mode   = spec.v_placement_mode
        p_pitch  = spec.v_pitch_m
        p_count  = spec.v_count_n
        do_hole  = spec.v_holes_enabled  and spec.v_hole_diameter_m > 0
        do_slot  = spec.v_slots_enabled  and spec.v_slot_width_m > 0  and spec.v_slot_length_m > 0
        do_tab   = spec.v_tabs_enabled   and spec.v_tab_width_m > 0   and spec.v_tab_height_m > 0
        do_lslot = (spec.v_l_slot_enabled
                    and spec.v_l_slot_length_m > 0
                    and spec.v_l_slot_width_m  > 0
                    and spec.v_l_slot_track_m  > 0)
        hole_d   = spec.v_hole_diameter_m
        slot_w   = spec.v_slot_width_m
        slot_l   = spec.v_slot_length_m
        tab_w    = spec.v_tab_width_m
        tab_h    = spec.v_tab_height_m
        tab_i    = spec.v_tab_inset_m
        ls_len   = spec.v_l_slot_length_m
        ls_wid   = spec.v_l_slot_width_m
        ls_trk   = spec.v_l_slot_track_m
    else:  # top / bottom
        p_mode   = spec.h_placement_mode
        p_pitch  = spec.h_pitch_m
        p_count  = spec.h_count_n
        do_hole  = spec.h_holes_enabled  and spec.h_hole_diameter_m > 0
        do_slot  = spec.h_slots_enabled  and spec.h_slot_width_m > 0  and spec.h_slot_length_m > 0
        do_tab   = spec.h_tabs_enabled   and spec.h_tab_width_m > 0   and spec.h_tab_height_m > 0
        do_lslot = (spec.h_l_slot_enabled
                    and spec.h_l_slot_length_m > 0
                    and spec.h_l_slot_width_m  > 0
                    and spec.h_l_slot_track_m  > 0)
        hole_d   = spec.h_hole_diameter_m
        slot_w   = spec.h_slot_width_m
        slot_l   = spec.h_slot_length_m
        tab_w    = spec.h_tab_width_m
        tab_h    = spec.h_tab_height_m
        tab_i    = spec.h_tab_inset_m
        ls_len   = spec.h_l_slot_length_m
        ls_wid   = spec.h_l_slot_width_m
        ls_trk   = spec.h_l_slot_track_m

    def place(feature_type: MountFeatureType, normal_m: float, half_tangent_m: float, extra_inset_m: float = 0.0):
        dist = _normal_distance_m(depth_m, normal_m, spec, extra_inset_m=extra_inset_m)
        if dist is None:
            _append_warning(
                warnings,
                f"Panel r{panel.row+1} c{panel.col+1}: {feature_type} on {side} skipped (depth/offset conflict).",
            )
            return

        positions = _center_positions(
            span_start,
            span_end,
            half_tangent_m,
            p_mode,
            p_pitch,
            p_count,
        )
        if not positions:
            _append_warning(
                warnings,
                f"Panel r{panel.row+1} c{panel.col+1}: {feature_type} on {side} skipped (no valid positions).",
            )
            return

        for pos_m in positions:
            cx_m, cy_m = _center_from_side(panel, side, pos_m, dist)
            if feature_type == "hole":
                f = MountFeature(
                    feature_type="hole",
                    side=side,
                    cx_m=cx_m,
                    cy_m=cy_m,
                    diameter_m=hole_d,
                )
            elif feature_type == "slot":
                f = MountFeature(
                    feature_type="slot",
                    side=side,
                    cx_m=cx_m,
                    cy_m=cy_m,
                    slot_w_m=slot_w,
                    slot_l_m=slot_l,
                )
            elif feature_type == "l_slot":
                f = MountFeature(
                    feature_type="l_slot",
                    side=side,
                    cx_m=cx_m,
                    cy_m=cy_m,
                    l_length_m=ls_len,
                    l_width_m=ls_wid,
                    l_track_m=ls_trk,
                )
            else:  # tab
                f = MountFeature(
                    feature_type="tab",
                    side=side,
                    cx_m=cx_m,
                    cy_m=cy_m,
                    tab_w_m=tab_w,
                    tab_h_m=tab_h,
                    tab_inset_m=tab_i,
                )

            if _feature_inside_flange(panel, f):
                panel.mount_features.append(f)
            else:
                _append_warning(
                    warnings,
                    f"Panel r{panel.row+1} c{panel.col+1}: {feature_type} on {side} skipped (outside flange band).",
                )

    if do_hole:
        place("hole",   hole_d, hole_d * 0.5)
    if do_slot:
        place("slot",   slot_w, slot_l * 0.5)
    if do_tab:
        place("tab",    tab_h,  tab_w  * 0.5, extra_inset_m=tab_i)
    if do_lslot:
        # Normal extent (into flange) = l_slot_width; tangential half = l_slot_length / 2.
        place("l_slot", ls_wid, ls_len * 0.5)


def _build_mount_mark(panel: PanelData, spec: MountingSpec) -> Optional[MountMark]:
    if not spec.numbering_enabled:
        return None
    if spec.numbering_text_size_m <= 0:
        return None

    g = panel.gross_rect
    n = panel.net_rect

    mark_gap_m = max(spec.numbering_text_size_m * 1.2, 0.004)
    keepout_m = max(spec.corner_keepout_m, mark_gap_m)

    center_x = g.x_m + g.w_m * 0.5
    center_y = g.y_m + g.h_m * 0.5
    top_y = (g.y_m + n.y_m) * 0.5
    bottom_y = (g.y_m + g.h_m + n.y_m + n.h_m) * 0.5
    left_x = (g.x_m + n.x_m) * 0.5
    right_x = (g.x_m + g.w_m + n.x_m + n.w_m) * 0.5

    x_lo = g.x_m + keepout_m
    x_hi = g.x_m + g.w_m - keepout_m
    y_lo = g.y_m + keepout_m
    y_hi = g.y_m + g.h_m - keepout_m

    def _clamp(value_m: float, lo_m: float, hi_m: float) -> float:
        if hi_m < lo_m:
            return (lo_m + hi_m) * 0.5
        return max(lo_m, min(hi_m, value_m))

    def _feature_radius_m(feature: MountFeature) -> float:
        x0, y0, x1, y1 = _feature_bbox(feature)
        return max(x1 - x0, y1 - y0) * 0.5

    def _clear_of_mount_features(x_m: float, y_m: float) -> bool:
        if not panel.mount_features:
            return True
        r_mark = max(spec.numbering_text_size_m * 0.8, 0.0025)
        for feature in panel.mount_features:
            r_feat = _feature_radius_m(feature)
            min_d = r_mark + r_feat + max(0.0015, spec.numbering_text_size_m * 0.35)
            dx = x_m - feature.cx_m
            dy = y_m - feature.cy_m
            if (dx * dx + dy * dy) < (min_d * min_d):
                return False
        return True

    def _pick_valid(candidates: List[tuple[float, float]]) -> Optional[tuple[float, float]]:
        for x_m, y_m in candidates:
            if _point_in_flange(panel, x_m, y_m) and _clear_of_mount_features(x_m, y_m):
                return x_m, y_m
        for x_m, y_m in candidates:
            if _point_in_flange(panel, x_m, y_m):
                return x_m, y_m
        return None

    near_feature_candidates: List[tuple[float, float]] = []
    if panel.mount_features:
        anchor = min(
            panel.mount_features,
            key=lambda f: (f.cx_m - center_x) ** 2 + (f.cy_m - center_y) ** 2,
        )
        if anchor.side in ("left", "right"):
            near_feature_candidates.extend(
                [
                    (anchor.cx_m, _clamp(anchor.cy_m - mark_gap_m, y_lo, y_hi)),
                    (anchor.cx_m, _clamp(anchor.cy_m + mark_gap_m, y_lo, y_hi)),
                    (anchor.cx_m, _clamp(anchor.cy_m - 2.0 * mark_gap_m, y_lo, y_hi)),
                    (anchor.cx_m, _clamp(anchor.cy_m + 2.0 * mark_gap_m, y_lo, y_hi)),
                ]
            )
        else:
            near_feature_candidates.extend(
                [
                    (_clamp(anchor.cx_m - mark_gap_m, x_lo, x_hi), anchor.cy_m),
                    (_clamp(anchor.cx_m + mark_gap_m, x_lo, x_hi), anchor.cy_m),
                    (_clamp(anchor.cx_m - 2.0 * mark_gap_m, x_lo, x_hi), anchor.cy_m),
                    (_clamp(anchor.cx_m + 2.0 * mark_gap_m, x_lo, x_hi), anchor.cy_m),
                ]
            )
        if anchor.side == "left":
            near_feature_candidates.append((left_x, _clamp(anchor.cy_m, y_lo, y_hi)))
        elif anchor.side == "right":
            near_feature_candidates.append((right_x, _clamp(anchor.cy_m, y_lo, y_hi)))
        elif anchor.side == "top":
            near_feature_candidates.append((_clamp(anchor.cx_m, x_lo, x_hi), top_y))
        else:
            near_feature_candidates.append((_clamp(anchor.cx_m, x_lo, x_hi), bottom_y))

    position_to_candidates: Dict[MountCorner, List[tuple[float, float]]] = {
        "top_left": [
            (_clamp(g.x_m + keepout_m, x_lo, x_hi), top_y),
            (_clamp(g.x_m + keepout_m * 1.5, x_lo, x_hi), top_y),
            (left_x, _clamp(g.y_m + keepout_m, y_lo, y_hi)),
        ],
        "top_right": [
            (_clamp(g.x_m + g.w_m - keepout_m, x_lo, x_hi), top_y),
            (_clamp(g.x_m + g.w_m - keepout_m * 1.5, x_lo, x_hi), top_y),
            (right_x, _clamp(g.y_m + keepout_m, y_lo, y_hi)),
        ],
        "bottom_left": [
            (_clamp(g.x_m + keepout_m, x_lo, x_hi), bottom_y),
            (_clamp(g.x_m + keepout_m * 1.5, x_lo, x_hi), bottom_y),
            (left_x, _clamp(g.y_m + g.h_m - keepout_m, y_lo, y_hi)),
        ],
        "bottom_right": [
            (_clamp(g.x_m + g.w_m - keepout_m, x_lo, x_hi), bottom_y),
            (_clamp(g.x_m + g.w_m - keepout_m * 1.5, x_lo, x_hi), bottom_y),
            (right_x, _clamp(g.y_m + g.h_m - keepout_m, y_lo, y_hi)),
        ],
        "top_center": [
            (_clamp(center_x, x_lo, x_hi), top_y),
        ],
        "right_center": [
            (right_x, _clamp(center_y, y_lo, y_hi)),
        ],
        "bottom_center": [
            (_clamp(center_x, x_lo, x_hi), bottom_y),
        ],
        "left_center": [
            (left_x, _clamp(center_y, y_lo, y_hi)),
        ],
        "near_features": near_feature_candidates + [(_clamp(center_x, x_lo, x_hi), top_y)],
    }

    x_m = None
    y_m = None
    candidates = position_to_candidates.get(spec.numbering_corner, position_to_candidates["top_center"])
    selected = _pick_valid(candidates)
    if selected is None:
        fallback_order = ["top_center", "bottom_center", "left_center", "right_center"]
        for key in fallback_order:
            selected = _pick_valid(position_to_candidates[key])  # type: ignore[index]
            if selected is not None:
                break
    if selected is None:
        return None
    x_m, y_m = selected

    text = f"P{panel.row+1}-{panel.col+1}"
    return MountMark(text=text, x_m=x_m, y_m=y_m, text_size_m=spec.numbering_text_size_m)


def generate_mounting_features(panel: PanelData, spec: MountingSpec) -> List[str]:
    warnings: List[str] = []
    panel.mount_features.clear()
    panel.mount_mark = None

    if not spec.enabled:
        return warnings

    sides = _selected_sides(spec)
    if not sides:
        _append_warning(
            warnings,
            f"Panel r{panel.row+1} c{panel.col+1}: mounting enabled with no side selected.",
        )
        return warnings

    # Determine which sides have a feature type configured on their axis.
    has_v_type = (spec.v_holes_enabled or spec.v_slots_enabled
                  or spec.v_tabs_enabled or spec.v_l_slot_enabled)
    has_h_type = (spec.h_holes_enabled or spec.h_slots_enabled
                  or spec.h_tabs_enabled or spec.h_l_slot_enabled)

    # Filter sides list so "None" axis combos produce no features on those edges.
    sides = [
        s for s in sides
        if (s in ("left", "right") and has_v_type)
        or (s in ("top",  "bottom") and has_h_type)
    ]
    if not sides:
        _append_warning(
            warnings,
            f"Panel r{panel.row+1} c{panel.col+1}: mounting enabled but no feature type selected on any active side.",
        )
        return warnings

    for side in sides:
        _add_feature_for_side(panel, spec, side, warnings)

    panel.mount_mark = _build_mount_mark(panel, spec)
    if spec.numbering_enabled and panel.mount_mark is None:
        _append_warning(
            warnings,
            f"Panel r{panel.row+1} c{panel.col+1}: numbering skipped (no valid flange numbering position).",
        )

    return warnings


def generate_mounting_features_for_panels(
    panels: List[PanelData],
    spec: MountingSpec,
) -> Dict[str, object]:
    all_warnings: List[str] = []
    total_features = 0
    total_marks = 0

    if not spec.enabled:
        for p in panels:
            p.mount_features.clear()
            p.mount_mark = None
        return {
            "enabled": False,
            "features": 0,
            "marks": 0,
            "warnings": all_warnings,
        }

    for panel in panels:
        w = generate_mounting_features(panel, spec)
        all_warnings.extend(w)
        total_features += len(panel.mount_features)
        total_marks += 1 if panel.mount_mark is not None else 0

    return {
        "enabled": True,
        "features": total_features,
        "marks": total_marks,
        "warnings": all_warnings,
    }
