from __future__ import annotations

from .contracts import ScenePacket


def build_panel_boxes_from_fold_meta(
    panel_fold_meta: list[tuple[float, float, float, float, float, float, float, float, int, int]],
    thickness_m: float,
    back_lip_gap_mm: float = 2.0,
) -> tuple[
    list[tuple[float, float, float, float, float, float]],
    list[int],
    list[tuple[int, int]],
]:
    panel_boxes: list[tuple[float, float, float, float, float, float]] = []
    panel_mat_ids: list[int] = []
    panel_layout_rc: list[tuple[int, int]] = []

    bend_w = max(1e-6, float(thickness_m))
    gap_m = max(0.0, float(back_lip_gap_mm)) / 1000.0

    def _append_box(
        x0: float,
        y0: float,
        z0: float,
        x1: float,
        y1: float,
        z1: float,
        mat_id: int,
        row: int,
        col: int,
    ) -> None:
        if (x1 - x0) <= 1e-9 or (y1 - y0) <= 1e-9:
            return
        panel_boxes.append((float(x0), float(y0), float(z0), float(x1), float(y1), float(z1)))
        panel_mat_ids.append(int(mat_id))
        panel_layout_rc.append((int(row), int(col)))

    for item in panel_fold_meta:
        if len(item) < 10:
            continue
        nx0, ny0, nx1, ny1, left, right, top, bottom, row, col = item
        nx0 = float(nx0)
        ny0 = float(ny0)
        nx1 = float(nx1)
        ny1 = float(ny1)
        left = max(0.0, float(left))
        right = max(0.0, float(right))
        top = max(0.0, float(top))
        bottom = max(0.0, float(bottom))
        row_i = int(row)
        col_i = int(col)

        _append_box(nx0, ny0, -thickness_m, nx1, ny1, 0.0, 0, row_i, col_i)

        if left > 1e-9:
            z0 = -(thickness_m + left)
            z1 = -thickness_m
            _append_box(nx0 - bend_w, ny0, z0, nx0, ny1, z1, 1, row_i, col_i)
            lx1 = nx0 - bend_w - gap_m
            lx0 = lx1 - bend_w
            _append_box(lx0, ny0, z0, lx1, ny1, z1, 1, row_i, col_i)

        if right > 1e-9:
            z0 = -(thickness_m + right)
            z1 = -thickness_m
            _append_box(nx1, ny0, z0, nx1 + bend_w, ny1, z1, 1, row_i, col_i)
            rx0 = nx1 + bend_w + gap_m
            rx1 = rx0 + bend_w
            _append_box(rx0, ny0, z0, rx1, ny1, z1, 1, row_i, col_i)

        if top > 1e-9:
            z0 = -(thickness_m + top)
            z1 = -thickness_m
            _append_box(nx0, ny0 - bend_w, z0, nx1, ny0, z1, 1, row_i, col_i)
            ty1 = ny0 - bend_w - gap_m
            ty0 = ty1 - bend_w
            _append_box(nx0, ty0, z0, nx1, ty1, z1, 1, row_i, col_i)

        if bottom > 1e-9:
            z0 = -(thickness_m + bottom)
            z1 = -thickness_m
            _append_box(nx0, ny1, z0, nx1, ny1 + bend_w, z1, 1, row_i, col_i)
            by0 = ny1 + bend_w + gap_m
            by1 = by0 + bend_w
            _append_box(nx0, by0, z0, nx1, by1, z1, 1, row_i, col_i)

    return panel_boxes, panel_mat_ids, panel_layout_rc


def build_scene_packet_from_panels(
    panels: list,
    thickness_m: float,
    project_spacing_m: float,
    installation_zero_gap: bool = True,
) -> ScenePacket:
    spacing = 0.0 if installation_zero_gap else max(0.0, float(project_spacing_m))
    packet = ScenePacket(
        thickness_m=max(0.0001, float(thickness_m)),
        project_spacing_m=max(0.0, float(project_spacing_m)),
        layout_mode="installation_zero_gap" if installation_zero_gap else "project_spacing",
    )

    if not panels:
        return packet

    panel_w = panels[0].gross_rect.w_m
    panel_h = panels[0].gross_rect.h_m
    max_row = 0
    max_col = 0
    for panel_idx, panel in enumerate(panels):
        x_off = panel.col * (panel_w + spacing)
        y_off = panel.row * (panel_h + spacing)
        g = panel.gross_rect
        n = panel.net_rect
        left = max(0.0, n.x_m - g.x_m)
        right = max(0.0, (g.x_m + g.w_m) - (n.x_m + n.w_m))
        top = max(0.0, n.y_m - g.y_m)
        bottom = max(0.0, (g.y_m + g.h_m) - (n.y_m + n.h_m))

        nx0 = left
        nx1 = max(left, g.w_m - right)
        ny0 = top
        ny1 = max(top, g.h_m - bottom)

        packet.panel_boxes.append(
            (
                float(x_off + nx0),
                float(y_off + ny0),
                float(-packet.thickness_m),
                float(x_off + nx1),
                float(y_off + ny1),
                0.0,
            )
        )
        packet.panel_mat_ids.append(0)
        bend_w = max(packet.thickness_m, 1e-6)
        if left > 1e-9:
            x1 = min(nx1, nx0 + bend_w)
            if x1 > nx0 + 1e-9:
                packet.panel_boxes.append(
                    (
                        float(x_off + nx0),
                        float(y_off + ny0),
                        float(-(packet.thickness_m + left)),
                        float(x_off + x1),
                        float(y_off + ny1),
                        float(-packet.thickness_m),
                    )
                )
                packet.panel_mat_ids.append(1)
        if right > 1e-9:
            x0 = max(nx0, nx1 - bend_w)
            if nx1 > x0 + 1e-9:
                packet.panel_boxes.append(
                    (
                        float(x_off + x0),
                        float(y_off + ny0),
                        float(-(packet.thickness_m + right)),
                        float(x_off + nx1),
                        float(y_off + ny1),
                        float(-packet.thickness_m),
                    )
                )
                packet.panel_mat_ids.append(1)
        if top > 1e-9:
            y1 = min(ny1, ny0 + bend_w)
            if y1 > ny0 + 1e-9:
                packet.panel_boxes.append(
                    (
                        float(x_off + nx0),
                        float(y_off + ny0),
                        float(-(packet.thickness_m + top)),
                        float(x_off + nx1),
                        float(y_off + y1),
                        float(-packet.thickness_m),
                    )
                )
                packet.panel_mat_ids.append(1)
        if bottom > 1e-9:
            y0 = max(ny0, ny1 - bend_w)
            if ny1 > y0 + 1e-9:
                packet.panel_boxes.append(
                    (
                        float(x_off + nx0),
                        float(y_off + y0),
                        float(-(packet.thickness_m + bottom)),
                        float(x_off + nx1),
                        float(y_off + ny1),
                        float(-packet.thickness_m),
                    )
                )
                packet.panel_mat_ids.append(1)

        for shape in panel.shapes:
            st = str(shape.shape_type).lower()
            if st == "square":
                shape_id = 1.0
            elif st == "diamond":
                shape_id = 2.0
            elif st == "triangle":
                shape_id = 3.0
            else:
                shape_id = 0.0
            packet.hole_instances.append(
                (
                    float(x_off + (shape.x_m - g.x_m)),
                    float(y_off + (shape.y_m - g.y_m)),
                    0.0,
                    float(shape.size_m),
                    shape_id,
                    float(panel_idx),
                    float(panel.row),
                    float(panel.col),
                )
            )
        max_row = max(max_row, int(panel.row))
        max_col = max(max_col, int(panel.col))

    packet.total_panels = len(panels)
    packet.total_holes = len(packet.hole_instances)
    packet.panel_rows = max_row + 1
    packet.panel_cols = max_col + 1
    return packet
