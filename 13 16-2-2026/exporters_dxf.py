import math
import os

import ezdxf

from panels import panel_outer_relief_profile_local

M_TO_MM = 1000.0


def _regular_polygon_points(cx: float, cy: float, radius: float, sides: int, rotation_rad: float = 0.0):
    return [
        (
            cx + radius * math.cos(rotation_rad + (i * 2.0 * math.pi / float(sides))),
            cy + radius * math.sin(rotation_rad + (i * 2.0 * math.pi / float(sides))),
        )
        for i in range(max(3, int(sides)))
    ]


def _star_points(cx: float, cy: float, outer_radius: float, inner_radius: float, points_count: int = 5):
    pts = []
    for i in range(max(2, int(points_count)) * 2):
        radius = outer_radius if i % 2 == 0 else inner_radius
        angle = (-math.pi / 2.0) + (i * math.pi / float(points_count))
        pts.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return pts


def _ensure_layer(doc, name: str, color: int):
    if name in doc.layers:
        return
    doc.layers.new(name, dxfattribs={"color": color})


def _add_panel_rect(msp, x_m, y_m, w_m, h_m, color=7):
    x = x_m * M_TO_MM
    y = y_m * M_TO_MM
    w = w_m * M_TO_MM
    h = h_m * M_TO_MM
    msp.add_lwpolyline(
        [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)],
        dxfattribs={"color": color},
    )


def _add_panel_outer_relief(msp, panel, x_offset_m: float, y_offset_m: float, color=7):
    pts_local = panel_outer_relief_profile_local(panel)
    pts = [((x_offset_m + x_m) * M_TO_MM, (y_offset_m + y_m) * M_TO_MM) for x_m, y_m in pts_local]
    msp.add_lwpolyline(pts, dxfattribs={"color": color})


def _add_shape(msp, shape, x_offset_m, y_offset_m, panel_gross_rect):
    cx_m = x_offset_m + (shape.x_m - panel_gross_rect.x_m)
    cy_m = y_offset_m + (shape.y_m - panel_gross_rect.y_m)
    half_m = shape.size_m / 2.0

    cx = cx_m * M_TO_MM
    cy = cy_m * M_TO_MM
    half = half_m * M_TO_MM

    st = shape.shape_type.lower()

    if st == "circle":
        msp.add_circle((cx, cy), radius=half, dxfattribs={"color": 7})
    elif st == "square":
        pts = [
            (cx - half, cy - half),
            (cx + half, cy - half),
            (cx + half, cy + half),
            (cx - half, cy + half),
            (cx - half, cy - half),
        ]
        msp.add_lwpolyline(pts, dxfattribs={"color": 7})
    elif st == "diamond":
        pts = [
            (cx, cy - half),
            (cx + half, cy),
            (cx, cy + half),
            (cx - half, cy),
            (cx, cy - half),
        ]
        msp.add_lwpolyline(pts, dxfattribs={"color": 7})
    elif st == "triangle":
        pts = [
            (cx, cy - half),
            (cx - half, cy + half),
            (cx + half, cy + half),
            (cx, cy - half),
        ]
        msp.add_lwpolyline(pts, dxfattribs={"color": 7})
    elif st == "hexagon":
        pts = _regular_polygon_points(cx, cy, half, 6, rotation_rad=-math.pi / 6.0)
        pts.append(pts[0])
        msp.add_lwpolyline(pts, dxfattribs={"color": 7})
    elif st == "star":
        pts = _star_points(cx, cy, half, half * 0.45, 5)
        pts.append(pts[0])
        msp.add_lwpolyline(pts, dxfattribs={"color": 7})
    else:
        msp.add_circle((cx, cy), radius=half, dxfattribs={"color": 7})


def _l_slot_dxf_points(cx: float, cy: float, feature) -> list[tuple[float, float]]:
    """Return the 7 DXF lwpolyline vertices (closed) for an L-slot feature.

    Hardcoded orientations (model-space coords: Y increases downward):
      RIGHT  – long arm UP (vertical, inner/left side), entry arm RIGHT (outward, bottom)
      LEFT   – long arm UP (vertical, inner/right side), entry arm LEFT (outward, bottom)
      TOP    – long arm HORIZONTAL, entry arm UP (outward, top-left corner)
      BOTTOM – long arm HORIZONTAL, entry arm DOWN (outward, bottom-left corner)

    Coordinates are in mm (DXF model-space).
    """
    ll = feature.l_length_m * M_TO_MM   # extent of the long arm
    lw = feature.l_width_m  * M_TO_MM   # depth of the entry arm
    tw = feature.l_track_m  * M_TO_MM   # track width
    side = feature.side

    if side in ("top", "bottom"):
        # Long arm runs HORIZONTALLY.  Bounding box: ll wide × lw tall.
        hw = ll * 0.5
        hh = lw * 0.5
        if side == "top":
            # Long arm at BOTTOM; entry arm on LEFT going UP (outward).
            pts = [
                (cx - hw,       cy - hh),        # top-left  (entry exit, outward)
                (cx - hw + tw,  cy - hh),         # top-right of entry arm
                (cx - hw + tw,  cy + hh - tw),    # inner elbow
                (cx + hw,       cy + hh - tw),    # inner right of long arm
                (cx + hw,       cy + hh),          # bottom-right
                (cx - hw,       cy + hh),          # bottom-left
                (cx - hw,       cy - hh),          # close
            ]
        else:  # bottom
            # Long arm at TOP; entry arm on LEFT going DOWN (outward).
            pts = [
                (cx - hw,       cy - hh),          # top-left
                (cx + hw,       cy - hh),          # top-right of long arm
                (cx + hw,       cy - hh + tw),     # inner right of long arm
                (cx - hw + tw,  cy - hh + tw),     # inner elbow
                (cx - hw + tw,  cy + hh),          # bottom-right of entry arm (outward)
                (cx - hw,       cy + hh),          # bottom-left (outward)
                (cx - hw,       cy - hh),          # close
            ]
    else:
        # Long arm runs VERTICALLY.  Bounding box: lw wide × ll tall.
        hw = lw * 0.5
        hh = ll * 0.5
        if side == "right":
            # Long arm UP on LEFT (inner) side; entry arm at BOTTOM going RIGHT (outward).
            pts = [
                (cx - hw,       cy - hh),          # top-left  (top of long arm)
                (cx - hw + tw,  cy - hh),           # top-right of long arm
                (cx - hw + tw,  cy + hh - tw),      # inner elbow
                (cx + hw,       cy + hh - tw),      # inner right of entry arm
                (cx + hw,       cy + hh),            # bottom-right (outward)
                (cx - hw,       cy + hh),            # bottom-left
                (cx - hw,       cy - hh),            # close
            ]
        else:  # left
            # Long arm UP on RIGHT (inner) side; entry arm at BOTTOM going LEFT (outward).
            pts = [
                (cx + hw - tw,  cy - hh),           # top-left of long arm
                (cx + hw,       cy - hh),            # top-right (top of long arm)
                (cx + hw,       cy + hh),            # bottom-right
                (cx - hw,       cy + hh),            # bottom-left (outward)
                (cx - hw,       cy + hh - tw),       # inner left of entry arm
                (cx + hw - tw,  cy + hh - tw),       # inner elbow
                (cx + hw - tw,  cy - hh),            # close
            ]

    return pts


def _add_mount_feature(msp, feature, x_offset_m, y_offset_m, panel_gross_rect):
    cx_m = x_offset_m + (feature.cx_m - panel_gross_rect.x_m)
    cy_m = y_offset_m + (feature.cy_m - panel_gross_rect.y_m)
    cx = cx_m * M_TO_MM
    cy = cy_m * M_TO_MM

    attrs = {"layer": "MOUNT", "color": 1}
    if feature.feature_type == "hole":
        r = feature.diameter_m * 0.5 * M_TO_MM
        msp.add_circle((cx, cy), radius=r, dxfattribs=attrs)
        return

    if feature.feature_type == "slot":
        w = feature.slot_w_m * M_TO_MM
        l = feature.slot_l_m * M_TO_MM
        r = w * 0.5
        if l <= w + 1e-9:
            msp.add_circle((cx, cy), radius=r, dxfattribs=attrs)
            return

        if feature.side in ("top", "bottom"):
            x_left = cx - (l * 0.5 - r)
            x_right = cx + (l * 0.5 - r)
            y_top = cy - r
            y_bottom = cy + r

            msp.add_line((x_left, y_top), (x_right, y_top), dxfattribs=attrs)
            msp.add_arc((x_right, cy), radius=r, start_angle=270, end_angle=90, dxfattribs=attrs)
            msp.add_line((x_right, y_bottom), (x_left, y_bottom), dxfattribs=attrs)
            msp.add_arc((x_left, cy), radius=r, start_angle=90, end_angle=270, dxfattribs=attrs)
        else:
            y_top = cy - (l * 0.5 - r)
            y_bottom = cy + (l * 0.5 - r)
            x_left = cx - r
            x_right = cx + r

            msp.add_line((x_right, y_top), (x_right, y_bottom), dxfattribs=attrs)
            msp.add_arc((cx, y_bottom), radius=r, start_angle=0, end_angle=180, dxfattribs=attrs)
            msp.add_line((x_left, y_bottom), (x_left, y_top), dxfattribs=attrs)
            msp.add_arc((cx, y_top), radius=r, start_angle=180, end_angle=360, dxfattribs=attrs)
        return

    if feature.feature_type == "l_slot":
        pts = _l_slot_dxf_points(cx, cy, feature)
        msp.add_lwpolyline(pts, dxfattribs=attrs)
        return

    if feature.side in ("top", "bottom"):
        hw = feature.tab_w_m * 0.5 * M_TO_MM
        hh = feature.tab_h_m * 0.5 * M_TO_MM
    else:
        hw = feature.tab_h_m * 0.5 * M_TO_MM
        hh = feature.tab_w_m * 0.5 * M_TO_MM
    pts = [
        (cx - hw, cy - hh),
        (cx + hw, cy - hh),
        (cx + hw, cy + hh),
        (cx - hw, cy + hh),
        (cx - hw, cy - hh),
    ]
    msp.add_lwpolyline(pts, dxfattribs=attrs)


def _add_mark(msp, mark, x_offset_m, y_offset_m, panel_gross_rect):
    x_m = x_offset_m + (mark.x_m - panel_gross_rect.x_m)
    y_m = y_offset_m + (mark.y_m - panel_gross_rect.y_m)
    x = x_m * M_TO_MM
    y = y_m * M_TO_MM
    h = max(0.1, mark.text_size_m * M_TO_MM)

    t = msp.add_text(mark.text, dxfattribs={"layer": "MARK", "color": 6, "height": h})
    t.dxf.insert = (x, y)


def export_dxf_one_file(
    panels,
    out_path,
    spacing_m: float,
    include_mount: bool = True,
    include_mark: bool = False,
    placements_m: list[tuple[float, float]] | None = None,
):
    doc = ezdxf.new(dxfversion="R2010")
    msp = doc.modelspace()

    if not panels:
        doc.saveas(out_path)
        return

    has_mount = include_mount and any(p.mount_features for p in panels)
    has_mark = include_mark and any(p.mount_mark is not None for p in panels)
    if has_mount:
        _ensure_layer(doc, "MOUNT", 1)
    if has_mark:
        _ensure_layer(doc, "MARK", 6)

    pw = panels[0].gross_rect.w_m
    ph = panels[0].gross_rect.h_m

    for i, panel in enumerate(panels):
        if placements_m and len(placements_m) == len(panels):
            x_offset_m, y_offset_m = placements_m[i]
        else:
            x_offset_m = panel.col * (pw + spacing_m)
            y_offset_m = panel.row * (ph + spacing_m)

        _add_panel_outer_relief(msp, panel, x_offset_m, y_offset_m, color=7)

        _add_panel_rect(
            msp,
            x_offset_m + (panel.net_rect.x_m - panel.gross_rect.x_m),
            y_offset_m + (panel.net_rect.y_m - panel.gross_rect.y_m),
            panel.net_rect.w_m,
            panel.net_rect.h_m,
            color=3,
        )

        for shape in panel.shapes:
            _add_shape(msp, shape, x_offset_m, y_offset_m, panel.gross_rect)

        if has_mount:
            for mf in panel.mount_features:
                _add_mount_feature(msp, mf, x_offset_m, y_offset_m, panel.gross_rect)

        if has_mark and panel.mount_mark is not None:
            _add_mark(msp, panel.mount_mark, x_offset_m, y_offset_m, panel.gross_rect)

    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    doc.saveas(out_path)


def export_dxf_multi_file(
    panels,
    out_dir,
    include_mount: bool = True,
    include_mark: bool = False,
):
    os.makedirs(out_dir, exist_ok=True)

    for panel in panels:
        doc = ezdxf.new(dxfversion="R2010")
        msp = doc.modelspace()

        has_mount = include_mount and bool(panel.mount_features)
        has_mark = include_mark and panel.mount_mark is not None
        if has_mount:
            _ensure_layer(doc, "MOUNT", 1)
        if has_mark:
            _ensure_layer(doc, "MARK", 6)

        _add_panel_outer_relief(msp, panel, 0.0, 0.0, color=7)
        _add_panel_rect(
            msp,
            (panel.net_rect.x_m - panel.gross_rect.x_m),
            (panel.net_rect.y_m - panel.gross_rect.y_m),
            panel.net_rect.w_m,
            panel.net_rect.h_m,
            color=3,
        )

        for shape in panel.shapes:
            _add_shape(msp, shape, 0.0, 0.0, panel.gross_rect)

        if has_mount:
            for mf in panel.mount_features:
                _add_mount_feature(msp, mf, 0.0, 0.0, panel.gross_rect)

        if has_mark and panel.mount_mark is not None:
            _add_mark(msp, panel.mount_mark, 0.0, 0.0, panel.gross_rect)

        filename = f"panel_r{panel.row+1}_c{panel.col+1}.dxf"
        out_path = os.path.join(out_dir, filename)
        doc.saveas(out_path)
