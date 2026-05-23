import os

import ezdxf

from panels import panel_outer_relief_profile_local

M_TO_MM = 1000.0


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
    else:
        msp.add_circle((cx, cy), radius=half, dxfattribs={"color": 7})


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

    for panel in panels:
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
