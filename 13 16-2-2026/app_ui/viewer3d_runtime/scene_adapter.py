from __future__ import annotations

from app_ui.viewer3d_runtime.contracts import InstallationScenePacketV1


_SHAPE_ID_MAP = {
    "circle": 0.0,
    "square": 1.0,
    "diamond": 2.0,
    "triangle": 3.0,
}

_SIDE_ID_MAP = {
    "left": 0.0,
    "right": 1.0,
    "top": 2.0,
    "bottom": 3.0,
}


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


def _flange_depths(panel) -> tuple[float, float, float, float]:
    gross = panel.gross_rect
    net = panel.net_rect
    left = max(0.0, float(net.x_m - gross.x_m))
    right = max(0.0, float((gross.x_m + gross.w_m) - (net.x_m + net.w_m)))
    top = max(0.0, float(net.y_m - gross.y_m))
    bottom = max(0.0, float((gross.y_m + gross.h_m) - (net.y_m + net.h_m)))
    return left, right, top, bottom


def _contiguous_origins(panels: list) -> tuple[dict[int, float], dict[int, float]]:
    if not panels:
        return {}, {}
    cols = sorted({int(p.col) for p in panels})
    rows = sorted({int(p.row) for p in panels})
    col_net_w: dict[int, float] = {}
    row_net_h: dict[int, float] = {}
    for panel in panels:
        col = int(panel.col)
        row = int(panel.row)
        col_net_w[col] = max(col_net_w.get(col, 0.0), max(0.0, float(panel.net_rect.w_m)))
        row_net_h[row] = max(row_net_h.get(row, 0.0), max(0.0, float(panel.net_rect.h_m)))

    col_origin: dict[int, float] = {}
    row_origin: dict[int, float] = {}
    x_acc = 0.0
    for col in cols:
        col_origin[col] = x_acc
        x_acc += col_net_w.get(col, 0.0)
    y_acc = 0.0
    for row in rows:
        row_origin[row] = y_acc
        y_acc += row_net_h.get(row, 0.0)
    return col_origin, row_origin


def _normalize_xy(packet: InstallationScenePacketV1) -> None:
    if not packet.panel_boxes:
        return
    min_x = min(b[0] for b in packet.panel_boxes)
    min_y = min(b[1] for b in packet.panel_boxes)
    if abs(min_x) <= 1e-12 and abs(min_y) <= 1e-12:
        return

    packet.panels_front_face = [
        (x0 - min_x, y0 - min_y, z0, x1 - min_x, y1 - min_y, z1)
        for (x0, y0, z0, x1, y1, z1) in packet.panels_front_face
    ]
    packet.panels_returns = [
        (x0 - min_x, y0 - min_y, z0, x1 - min_x, y1 - min_y, z1)
        for (x0, y0, z0, x1, y1, z1) in packet.panels_returns
    ]
    packet.panel_boxes = [
        (x0 - min_x, y0 - min_y, z0, x1 - min_x, y1 - min_y, z1)
        for (x0, y0, z0, x1, y1, z1) in packet.panel_boxes
    ]
    packet.hole_instances = [
        (cx - min_x, cy - min_y, cz, size, shape_id, panel_id, row, col)
        for (cx, cy, cz, size, shape_id, panel_id, row, col) in packet.hole_instances
    ]
    packet.perforation_instances = [
        (cx - min_x, cy - min_y, cz, size, shape_id, panel_id, row, col, domain_id, side_id)
        for (cx, cy, cz, size, shape_id, panel_id, row, col, domain_id, side_id) in packet.perforation_instances
    ]
    packet.mark_instances = [
        (txt, x - min_x, y - min_y, z, size, panel_id)
        for (txt, x, y, z, size, panel_id) in packet.mark_instances
    ]
    packet.panel_fold_meta = [
        (nx0 - min_x, ny0 - min_y, nx1 - min_x, ny1 - min_y, left, right, top, bottom, row, col)
        for (nx0, ny0, nx1, ny1, left, right, top, bottom, row, col) in packet.panel_fold_meta
    ]


def _compute_scene_anchor(packet: InstallationScenePacketV1) -> None:
    min_x = float("inf")
    min_y = float("inf")
    min_z = float("inf")
    max_x = float("-inf")
    max_y = float("-inf")
    max_z = float("-inf")

    for (x0, y0, z0, x1, y1, z1) in packet.panel_boxes:
        min_x = min(min_x, float(x0))
        min_y = min(min_y, float(y0))
        min_z = min(min_z, float(z0))
        max_x = max(max_x, float(x1))
        max_y = max(max_y, float(y1))
        max_z = max(max_z, float(z1))

    # Include perforation envelopes so camera anchor remains stable with rich mounting domains.
    for (cx, cy, cz, size, _shape_id, _panel_id, _row, _col, _domain_id, _side_id) in packet.perforation_instances:
        r = max(1e-6, float(size) * 0.5)
        min_x = min(min_x, float(cx) - r)
        min_y = min(min_y, float(cy) - r)
        min_z = min(min_z, float(cz) - max(1e-6, packet.thickness_m))
        max_x = max(max_x, float(cx) + r)
        max_y = max(max_y, float(cy) + r)
        max_z = max(max_z, float(cz))

    # Marks are visual-only but affect framing.
    for (_text, x, y, z, size, _panel_id) in packet.mark_instances:
        r = max(1e-6, float(size) * 0.5)
        min_x = min(min_x, float(x) - r)
        min_y = min(min_y, float(y) - r)
        min_z = min(min_z, float(z) - r)
        max_x = max(max_x, float(x) + r)
        max_y = max(max_y, float(y) + r)
        max_z = max(max_z, float(z) + r)

    if min_x == float("inf"):
        packet.scene_bounds = (0.0, 0.0, -packet.thickness_m, 1.0, 1.0, 0.0)
        packet.scene_anchor = (0.5, 0.5, -packet.thickness_m * 0.5)
        packet.scene_extents = (1.0, 1.0, max(0.01, packet.thickness_m))
        return

    w = max(1e-6, max_x - min_x)
    h = max(1e-6, max_y - min_y)
    d = max(1e-6, max_z - min_z)
    packet.scene_bounds = (min_x, min_y, min_z, max_x, max_y, max_z)
    packet.scene_anchor = ((min_x + max_x) * 0.5, (min_y + max_y) * 0.5, (min_z + max_z) * 0.5)
    packet.scene_extents = (w, h, d)


def build_installation_scene_packet(panels: list, thickness_m: float) -> InstallationScenePacketV1:
    packet = InstallationScenePacketV1(
        thickness_m=max(0.0001, float(thickness_m)),
        project_spacing_m=0.0,
        layout_mode="installation_auto",
    )
    if not panels:
        return packet

    col_origin, row_origin = _contiguous_origins(panels)
    bend_w = max(1e-6, float(thickness_m))

    max_row = 0
    max_col = 0
    panel_id = 0
    for panel in panels:
        row = int(panel.row)
        col = int(panel.col)
        max_row = max(max_row, row)
        max_col = max(max_col, col)

        net = panel.net_rect
        left, right, top, bottom = _flange_depths(panel)
        packet.flange_depths.append((left, right, top, bottom))

        x0 = float(col_origin.get(col, 0.0))
        y0 = float(row_origin.get(row, 0.0))
        x1 = x0 + max(0.0, float(net.w_m))
        y1 = y0 + max(0.0, float(net.h_m))
        if (x1 - x0) <= 1e-9 or (y1 - y0) <= 1e-9:
            panel_id += 1
            continue

        front = (x0, y0, -float(thickness_m), x1, y1, 0.0)
        packet.panels_front_face.append(front)
        packet.panel_boxes.append(front)
        packet.panel_mat_ids.append(0)
        packet.panel_layout_rc.append((row, col))
        packet.panel_meta.append((panel_id, row, col, 0))
        packet.panel_fold_meta.append((x0, y0, x1, y1, left, right, top, bottom, row, col))

        def _append_return(rx0: float, ry0: float, rx1: float, ry1: float, depth: float) -> None:
            if (rx1 - rx0) <= 1e-9 or (ry1 - ry0) <= 1e-9 or depth <= 1e-9:
                return
            z0 = -(float(thickness_m) + depth)
            z1 = -float(thickness_m)
            box = (rx0, ry0, z0, rx1, ry1, z1)
            packet.panels_returns.append(box)
            packet.panel_boxes.append(box)
            packet.panel_mat_ids.append(1)
            packet.panel_layout_rc.append((row, col))

        _append_return(x0 - bend_w, y0, x0, y1, left)
        _append_return(x1, y0, x1 + bend_w, y1, right)
        _append_return(x0, y0 - bend_w, x1, y0, top)
        _append_return(x0, y1, x1, y1 + bend_w, bottom)

        for shape in panel.shapes:
            rel_x = float(shape.x_m) - float(net.x_m)
            rel_y = float(shape.y_m) - float(net.y_m)
            cx = x0 + rel_x
            cy = y0 + rel_y
            shape_id = _SHAPE_ID_MAP.get(str(shape.shape_type).lower(), 0.0)
            size = max(1e-6, float(shape.size_m))
            packet.perforation_instances.append(
                (cx, cy, 0.0, size, shape_id, float(panel_id), float(row), float(col), 0.0, 0.0)
            )
            packet.hole_instances.append((cx, cy, 0.0, size, shape_id, float(panel_id), float(row), float(col)))

        for feature in getattr(panel, "mount_features", []):
            rel_x = float(feature.cx_m) - float(net.x_m)
            rel_y = float(feature.cy_m) - float(net.y_m)
            cx = x0 + rel_x
            cy = y0 + rel_y
            feature_type = str(feature.feature_type).lower()
            side_id = _SIDE_ID_MAP.get(str(feature.side).lower(), 0.0)
            if feature_type == "hole":
                domain_id = 1.0
                shape_id = 0.0
                size = max(1e-6, float(feature.diameter_m))
            elif feature_type == "slot":
                domain_id = 2.0
                shape_id = 1.0
                size = max(1e-6, float(max(feature.slot_w_m, feature.slot_l_m)))
            else:
                domain_id = 3.0
                shape_id = 1.0
                size = max(1e-6, float(max(feature.tab_w_m, feature.tab_h_m)))
            packet.perforation_instances.append(
                (cx, cy, 0.0, size, shape_id, float(panel_id), float(row), float(col), domain_id, side_id)
            )
            packet.hole_instances.append((cx, cy, 0.0, size, shape_id, float(panel_id), float(row), float(col)))

        mark = getattr(panel, "mount_mark", None)
        if mark is not None:
            rel_x = float(mark.x_m) - float(net.x_m)
            rel_y = float(mark.y_m) - float(net.y_m)
            packet.mark_instances.append(
                (str(mark.text), x0 + rel_x, y0 + rel_y, 0.0, max(1e-6, float(mark.text_size_m)), panel_id)
            )

        panel_id += 1

    _normalize_xy(packet)

    packet.total_panels = len(panels)
    packet.total_holes = len(packet.hole_instances)
    packet.panel_count = packet.total_panels
    packet.hole_count = len(packet.perforation_instances)
    packet.panel_rows = max_row + 1
    packet.panel_cols = max_col + 1

    _compute_scene_anchor(packet)

    return packet
