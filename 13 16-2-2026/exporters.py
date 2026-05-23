import os
from typing import List

from image_processing import meters_to_mm
from panels import PanelData, panel_outer_relief_profile_local


def _mount_feature_svg_elements(panel: PanelData, shape, x_offset_m: float, y_offset_m: float):
    cx_m = x_offset_m + (shape.cx_m - panel.gross_rect.x_m)
    cy_m = y_offset_m + (shape.cy_m - panel.gross_rect.y_m)
    cx = meters_to_mm(cx_m)
    cy = meters_to_mm(cy_m)

    lines: list[str] = []
    if shape.feature_type == "hole":
        r = meters_to_mm(shape.diameter_m * 0.5)
        lines.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" />')
        return lines

    if shape.feature_type == "slot":
        if shape.side in ("top", "bottom"):
            w = meters_to_mm(shape.slot_l_m)
            h = meters_to_mm(shape.slot_w_m)
            rx = meters_to_mm(shape.slot_w_m * 0.5)
        else:
            w = meters_to_mm(shape.slot_w_m)
            h = meters_to_mm(shape.slot_l_m)
            rx = meters_to_mm(shape.slot_w_m * 0.5)
        x = cx - w * 0.5
        y = cy - h * 0.5
        lines.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" ry="{rx}" />')
        return lines

    if shape.side in ("top", "bottom"):
        w = meters_to_mm(shape.tab_w_m)
        h = meters_to_mm(shape.tab_h_m)
    else:
        w = meters_to_mm(shape.tab_h_m)
        h = meters_to_mm(shape.tab_w_m)
    x = cx - w * 0.5
    y = cy - h * 0.5
    lines.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" />')
    return lines


def _panel_outer_svg_polyline(
    panel: PanelData,
    x_offset_m: float,
    y_offset_m: float,
    m_to_svg,
) -> str:
    pts_local = panel_outer_relief_profile_local(panel)
    pts = []
    for x_m, y_m in pts_local:
        x = m_to_svg(x_offset_m + x_m)
        y = m_to_svg(y_offset_m + y_m)
        pts.append(f"{x},{y}")
    points_str = " ".join(pts)
    return f'<polyline points="{points_str}" />'


def export_svg_one_file(
    panels: List[PanelData],
    out_path: str,
    spacing_m: float = 0.1,
    include_mount: bool = True,
    include_mark: bool = False,
):
    if not panels:
        return

    def m_to_svg(v_m: float) -> float:
        return meters_to_mm(v_m)

    max_row = max(p.row for p in panels)
    max_col = max(p.col for p in panels)
    rows = max_row + 1
    cols = max_col + 1

    pw = panels[0].gross_rect.w_m
    ph = panels[0].gross_rect.h_m

    total_w_m = cols * pw + (cols - 1) * spacing_m
    total_h_m = rows * ph + (rows - 1) * spacing_m

    svg_w = m_to_svg(total_w_m)
    svg_h = m_to_svg(total_h_m)

    lines: list[str] = []

    lines.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{svg_w}mm" height="{svg_h}mm" '
        f'viewBox="0 0 {svg_w} {svg_h}">'
    )

    lines.append(
        '<g id="panels_outer" stroke="black" fill="none" stroke-width="0.3">'
    )
    for panel in panels:
        x_offset_m = panel.col * (pw + spacing_m)
        y_offset_m = panel.row * (ph + spacing_m)
        lines.append(_panel_outer_svg_polyline(panel, x_offset_m, y_offset_m, m_to_svg))
    lines.append("</g>")

    lines.append(
        '<g id="panels_net" stroke="blue" fill="none" stroke-width="0.2">'
    )
    for panel in panels:
        x_offset_m = panel.col * (pw + spacing_m)
        y_offset_m = panel.row * (ph + spacing_m)

        nx = m_to_svg(
            x_offset_m + (panel.net_rect.x_m - panel.gross_rect.x_m)
        )
        ny = m_to_svg(
            y_offset_m + (panel.net_rect.y_m - panel.gross_rect.y_m)
        )
        nw = m_to_svg(panel.net_rect.w_m)
        nh = m_to_svg(panel.net_rect.h_m)

        lines.append(
            f'<rect x="{nx}" y="{ny}" width="{nw}" height="{nh}" />'
        )
    lines.append("</g>")

    lines.append('<g id="halftone" stroke="none" fill="black">')
    for panel in panels:
        x_offset_m = panel.col * (pw + spacing_m)
        y_offset_m = panel.row * (ph + spacing_m)

        for shape in panel.shapes:
            cx_m = x_offset_m + (shape.x_m - panel.gross_rect.x_m)
            cy_m = y_offset_m + (shape.y_m - panel.gross_rect.y_m)
            half_m = shape.size_m / 2.0

            cx = m_to_svg(cx_m)
            cy = m_to_svg(cy_m)
            half = m_to_svg(half_m)

            st = shape.shape_type.lower()

            if st == "circle":
                lines.append(
                    f'<circle cx="{cx}" cy="{cy}" r="{half}" />'
                )
            elif st == "square":
                x = cx - half
                y = cy - half
                size = 2 * half
                lines.append(
                    f'<rect x="{x}" y="{y}" width="{size}" height="{size}" />'
                )
            elif st == "diamond":
                x1 = cx
                y1 = cy - half
                x2 = cx + half
                y2 = cy
                x3 = cx
                y3 = cy + half
                x4 = cx - half
                y4 = cy
                points = f"{x1},{y1} {x2},{y2} {x3},{y3} {x4},{y4}"
                lines.append(
                    f'<polygon points="{points}" />'
                )
            elif st == "triangle":
                x1 = cx
                y1 = cy - half
                x2 = cx - half
                y2 = cy + half
                x3 = cx + half
                y3 = cy + half
                points = f"{x1},{y1} {x2},{y2} {x3},{y3}"
                lines.append(
                    f'<polygon points="{points}" />'
                )
            else:
                lines.append(
                    f'<circle cx="{cx}" cy="{cy}" r="{half}" />'
                )
    lines.append("</g>")

    has_mount = include_mount and any(p.mount_features for p in panels)
    if has_mount:
        lines.append('<g id="mounting" stroke="#C25B00" fill="none" stroke-width="0.25">')
        for panel in panels:
            x_offset_m = panel.col * (pw + spacing_m)
            y_offset_m = panel.row * (ph + spacing_m)
            for m in panel.mount_features:
                lines.extend(_mount_feature_svg_elements(panel, m, x_offset_m, y_offset_m))
        lines.append("</g>")

    has_mark = include_mark and any(p.mount_mark is not None for p in panels)
    if has_mark:
        lines.append('<g id="mark" stroke="none" fill="#8A2BE2">')
        for panel in panels:
            if panel.mount_mark is None:
                continue
            x_offset_m = panel.col * (pw + spacing_m)
            y_offset_m = panel.row * (ph + spacing_m)
            mx_m = x_offset_m + (panel.mount_mark.x_m - panel.gross_rect.x_m)
            my_m = y_offset_m + (panel.mount_mark.y_m - panel.gross_rect.y_m)
            mx = m_to_svg(mx_m)
            my = m_to_svg(my_m)
            fs = m_to_svg(panel.mount_mark.text_size_m)
            lines.append(f'<text x="{mx}" y="{my}" font-size="{fs}">{panel.mount_mark.text}</text>')
        lines.append("</g>")

    lines.append("</svg>")

    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def export_svg_multi_file(
    panels: List[PanelData],
    out_dir: str,
    include_mount: bool = True,
    include_mark: bool = False,
):
    os.makedirs(out_dir, exist_ok=True)

    def m_to_svg(v_m: float) -> float:
        return meters_to_mm(v_m)

    for panel in panels:
        pw = panel.gross_rect.w_m
        ph = panel.gross_rect.h_m

        svg_w = m_to_svg(pw)
        svg_h = m_to_svg(ph)

        lines: list[str] = []

        lines.append(
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{svg_w}mm" height="{svg_h}mm" '
            f'viewBox="0 0 {svg_w} {svg_h}">'
        )

        lines.append(
            '<g id="panel_outer" stroke="black" fill="none" stroke-width="0.3">'
        )
        lines.append(_panel_outer_svg_polyline(panel, 0.0, 0.0, m_to_svg))
        lines.append("</g>")

        lines.append(
            '<g id="panel_net" stroke="blue" fill="none" stroke-width="0.2">'
        )
        nx = m_to_svg(panel.net_rect.x_m - panel.gross_rect.x_m)
        ny = m_to_svg(panel.net_rect.y_m - panel.gross_rect.y_m)
        nw = m_to_svg(panel.net_rect.w_m)
        nh = m_to_svg(panel.net_rect.h_m)
        lines.append(
            f'<rect x="{nx}" y="{ny}" width="{nw}" height="{nh}" />'
        )
        lines.append("</g>")

        lines.append('<g id="halftone" stroke="none" fill="black">')
        for shape in panel.shapes:
            cx_m = shape.x_m - panel.gross_rect.x_m
            cy_m = shape.y_m - panel.gross_rect.y_m
            half_m = shape.size_m / 2.0

            cx = m_to_svg(cx_m)
            cy = m_to_svg(cy_m)
            half = m_to_svg(half_m)

            st = shape.shape_type.lower()

            if st == "circle":
                lines.append(
                    f'<circle cx="{cx}" cy="{cy}" r="{half}" />'
                )
            elif st == "square":
                x = cx - half
                y = cy - half
                size = 2 * half
                lines.append(
                    f'<rect x="{x}" y="{y}" width="{size}" height="{size}" />'
                )
            elif st == "diamond":
                x1 = cx
                y1 = cy - half
                x2 = cx + half
                y2 = cy
                x3 = cx
                y3 = cy + half
                x4 = cx - half
                y4 = cy
                points = f"{x1},{y1} {x2},{y2} {x3},{y3} {x4},{y4}"
                lines.append(
                    f'<polygon points="{points}" />'
                )
            elif st == "triangle":
                x1 = cx
                y1 = cy - half
                x2 = cx - half
                y2 = cy + half
                x3 = cx + half
                y3 = cy + half
                points = f"{x1},{y1} {x2},{y2} {x3},{y3}"
                lines.append(
                    f'<polygon points="{points}" />'
                )
            else:
                lines.append(
                    f'<circle cx="{cx}" cy="{cy}" r="{half}" />'
                )
        lines.append("</g>")

        if include_mount and panel.mount_features:
            lines.append('<g id="mounting" stroke="#C25B00" fill="none" stroke-width="0.25">')
            for m in panel.mount_features:
                lines.extend(_mount_feature_svg_elements(panel, m, 0.0, 0.0))
            lines.append("</g>")

        if include_mark and panel.mount_mark is not None:
            lines.append('<g id="mark" stroke="none" fill="#8A2BE2">')
            mx = m_to_svg(panel.mount_mark.x_m - panel.gross_rect.x_m)
            my = m_to_svg(panel.mount_mark.y_m - panel.gross_rect.y_m)
            fs = m_to_svg(panel.mount_mark.text_size_m)
            lines.append(f'<text x="{mx}" y="{my}" font-size="{fs}">{panel.mount_mark.text}</text>')
            lines.append("</g>")

        lines.append("</svg>")

        fname = f"panel_r{panel.row+1}_c{panel.col+1}.svg"
        out_path = os.path.join(out_dir, fname)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
