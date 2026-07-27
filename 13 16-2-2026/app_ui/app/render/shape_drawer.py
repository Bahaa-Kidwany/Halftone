from __future__ import annotations

import math

from PySide6 import QtCore, QtGui


DIMENSION_X_RED = "#E53935"   # Length (X-axis equivalent)
DIMENSION_Y_GREEN = "#43A047" # Width (Y-axis equivalent)
DIMENSION_Z_BLUE = "#1E88E5"  # Height/Depth (Z-axis equivalent)


def _regular_polygon_points(cx: float, cy: float, radius: float, sides: int, rotation_rad: float = 0.0):
    points = []
    for i in range(max(3, int(sides))):
        angle = rotation_rad + (i * 2.0 * math.pi / float(sides))
        points.append(QtCore.QPointF(cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return points


def _star_points(cx: float, cy: float, outer_radius: float, inner_radius: float, points_count: int = 5):
    points = []
    for i in range(max(2, int(points_count)) * 2):
        radius = outer_radius if i % 2 == 0 else inner_radius
        angle = (-math.pi / 2.0) + (i * math.pi / float(points_count))
        points.append(QtCore.QPointF(cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return points


def draw_shape_item(scene, st: str, cx: float, cy: float, half: float, pen: QtGui.QPen, brush: QtGui.QBrush):
    if st == "square":
        scene.addRect(cx - half, cy - half, 2 * half, 2 * half, pen, brush)
    elif st == "diamond":
        points = [
            QtCore.QPointF(cx, cy - half),
            QtCore.QPointF(cx + half, cy),
            QtCore.QPointF(cx, cy + half),
            QtCore.QPointF(cx - half, cy),
        ]
        scene.addPolygon(QtGui.QPolygonF(points), pen, brush)
    elif st == "triangle":
        points = [
            QtCore.QPointF(cx, cy - half),
            QtCore.QPointF(cx - half, cy + half),
            QtCore.QPointF(cx + half, cy + half),
        ]
        scene.addPolygon(QtGui.QPolygonF(points), pen, brush)
    elif st == "hexagon":
        points = _regular_polygon_points(cx, cy, half, 6, rotation_rad=-math.pi / 6.0)
        scene.addPolygon(QtGui.QPolygonF(points), pen, brush)
    elif st == "star":
        points = _star_points(cx, cy, half, half * 0.45, 5)
        scene.addPolygon(QtGui.QPolygonF(points), pen, brush)
    else:
        scene.addEllipse(cx - half, cy - half, 2 * half, 2 * half, pen, brush)


def draw_shape_on_painter(painter: QtGui.QPainter, st: str, cx: float, cy: float, half: float) -> None:
    if st == "square":
        painter.drawRect(QtCore.QRectF(cx - half, cy - half, 2 * half, 2 * half))
    elif st == "diamond":
        points = [
            QtCore.QPointF(cx, cy - half),
            QtCore.QPointF(cx + half, cy),
            QtCore.QPointF(cx, cy + half),
            QtCore.QPointF(cx - half, cy),
        ]
        painter.drawPolygon(QtGui.QPolygonF(points))
    elif st == "triangle":
        points = [
            QtCore.QPointF(cx, cy - half),
            QtCore.QPointF(cx - half, cy + half),
            QtCore.QPointF(cx + half, cy + half),
        ]
        painter.drawPolygon(QtGui.QPolygonF(points))
    elif st == "hexagon":
        points = _regular_polygon_points(cx, cy, half, 6, rotation_rad=-math.pi / 6.0)
        painter.drawPolygon(QtGui.QPolygonF(points))
    elif st == "star":
        points = _star_points(cx, cy, half, half * 0.45, 5)
        painter.drawPolygon(QtGui.QPolygonF(points))
    else:
        painter.drawEllipse(QtCore.QRectF(cx - half, cy - half, 2 * half, 2 * half))


def _add_measure_text(scene, text: str, x: float, y: float, color: QtGui.QColor, *, rotate: bool = False):
    item = scene.addText(text)
    font = item.font()
    font.setPointSize(8)
    font.setBold(True)
    item.setFont(font)
    item.setDefaultTextColor(color)
    br = item.boundingRect()
    item.setTransformOriginPoint(br.center())
    if rotate:
        item.setRotation(-90)
    item.setPos(x - br.width() * 0.5, y - br.height() * 0.5)
    item.setZValue(50.0)
    return item


def _dimension_pen(color: str) -> QtGui.QPen:
    pen = QtGui.QPen(QtGui.QColor(color))
    pen.setWidthF(2.0)
    pen.setCapStyle(QtCore.Qt.PenCapStyle.RoundCap)
    return pen


def _draw_arrow_line(scene, p1: QtCore.QPointF, p2: QtCore.QPointF, color: str, label: str, *, label_offset: QtCore.QPointF, vertical_label: bool = False):
    qcolor = QtGui.QColor(color)
    pen = _dimension_pen(color)
    line = scene.addLine(QtCore.QLineF(p1, p2), pen)
    line.setZValue(49.0)

    dx = p2.x() - p1.x()
    dy = p2.y() - p1.y()
    length = max(1e-9, math.hypot(dx, dy))
    ux = dx / length
    uy = dy / length
    px = -uy
    py = ux
    arrow = max(5.0, min(13.0, length * 0.22))

    for tip, direction in ((p1, 1.0), (p2, -1.0)):
        base = QtCore.QPointF(tip.x() + direction * ux * arrow, tip.y() + direction * uy * arrow)
        a = QtCore.QPointF(base.x() + px * arrow * 0.45, base.y() + py * arrow * 0.45)
        b = QtCore.QPointF(base.x() - px * arrow * 0.45, base.y() - py * arrow * 0.45)
        head = scene.addPolygon(QtGui.QPolygonF([tip, a, b]), pen, QtGui.QBrush(qcolor))
        head.setZValue(50.0)

    midpoint = QtCore.QPointF((p1.x() + p2.x()) * 0.5, (p1.y() + p2.y()) * 0.5)
    _add_measure_text(
        scene,
        label,
        midpoint.x() + label_offset.x(),
        midpoint.y() + label_offset.y(),
        qcolor,
        rotate=vertical_label,
    )


def _fmt_mm(value_m: float) -> str:
    value = float(value_m) * 1000.0
    text = f"{value:.1f}".rstrip("0").rstrip(".")
    return f"{text} mm"


def _draw_mount_measurement(scene, feature, cx: float, cy: float, m_to_px: float, measurement_key: str | None) -> None:
    key = str(measurement_key or "")
    side = feature.side
    is_horizontal_edge = side in ("top", "bottom")

    if feature.feature_type == "hole" and key == "hole_diameter":
        r = feature.diameter_m * 0.5 * m_to_px
        inner_r = max(1.0, r * 0.68)
        pen = _dimension_pen(DIMENSION_X_RED)
        item = scene.addEllipse(cx - inner_r, cy - inner_r, inner_r * 2.0, inner_r * 2.0, pen)
        item.setZValue(48.0)
        return

    if feature.feature_type == "slot":
        long_px = feature.slot_l_m * m_to_px
        short_px = feature.slot_w_m * m_to_px
        if is_horizontal_edge:
            w_px, h_px = long_px, short_px
        else:
            w_px, h_px = short_px, long_px
        gap = max(8.0, min(18.0, max(w_px, h_px) * 0.25))
        if key == "slot_width":
            if is_horizontal_edge:
                p1 = QtCore.QPointF(cx + w_px * 0.5 + gap, cy - h_px * 0.5)
                p2 = QtCore.QPointF(cx + w_px * 0.5 + gap, cy + h_px * 0.5)
                _draw_arrow_line(scene, p1, p2, DIMENSION_Y_GREEN, _fmt_mm(feature.slot_w_m), label_offset=QtCore.QPointF(14, 0), vertical_label=True)
            else:
                p1 = QtCore.QPointF(cx - w_px * 0.5, cy - h_px * 0.5 - gap)
                p2 = QtCore.QPointF(cx + w_px * 0.5, cy - h_px * 0.5 - gap)
                _draw_arrow_line(scene, p1, p2, DIMENSION_Y_GREEN, _fmt_mm(feature.slot_w_m), label_offset=QtCore.QPointF(0, -12))
        elif key == "slot_length":
            if is_horizontal_edge:
                p1 = QtCore.QPointF(cx - w_px * 0.5, cy - h_px * 0.5 - gap)
                p2 = QtCore.QPointF(cx + w_px * 0.5, cy - h_px * 0.5 - gap)
                _draw_arrow_line(scene, p1, p2, DIMENSION_X_RED, _fmt_mm(feature.slot_l_m), label_offset=QtCore.QPointF(0, -12))
            else:
                p1 = QtCore.QPointF(cx + w_px * 0.5 + gap, cy - h_px * 0.5)
                p2 = QtCore.QPointF(cx + w_px * 0.5 + gap, cy + h_px * 0.5)
                _draw_arrow_line(scene, p1, p2, DIMENSION_X_RED, _fmt_mm(feature.slot_l_m), label_offset=QtCore.QPointF(14, 0), vertical_label=True)
        return

    if feature.feature_type == "tab":
        if is_horizontal_edge:
            w_px = feature.tab_w_m * m_to_px
            h_px = feature.tab_h_m * m_to_px
        else:
            w_px = feature.tab_h_m * m_to_px
            h_px = feature.tab_w_m * m_to_px
        gap = max(8.0, min(18.0, max(w_px, h_px) * 0.25))
        if key == "tab_width":
            p1 = QtCore.QPointF(cx - w_px * 0.5, cy - h_px * 0.5 - gap)
            p2 = QtCore.QPointF(cx + w_px * 0.5, cy - h_px * 0.5 - gap)
            _draw_arrow_line(scene, p1, p2, DIMENSION_Y_GREEN, _fmt_mm(feature.tab_w_m), label_offset=QtCore.QPointF(0, -12))
        elif key == "tab_length":
            p1 = QtCore.QPointF(cx + w_px * 0.5 + gap, cy - h_px * 0.5)
            p2 = QtCore.QPointF(cx + w_px * 0.5 + gap, cy + h_px * 0.5)
            _draw_arrow_line(scene, p1, p2, DIMENSION_X_RED, _fmt_mm(feature.tab_h_m), label_offset=QtCore.QPointF(14, 0), vertical_label=True)
        elif key == "tab_inset":
            p1 = QtCore.QPointF(cx - w_px * 0.5, cy)
            p2 = QtCore.QPointF(cx + w_px * 0.5, cy)
            _draw_arrow_line(scene, p1, p2, DIMENSION_Z_BLUE, _fmt_mm(feature.tab_inset_m), label_offset=QtCore.QPointF(0, -12))
        return

    if feature.feature_type == "l_slot":
        if is_horizontal_edge:
            w_px = feature.l_length_m * m_to_px
            h_px = feature.l_width_m * m_to_px
        else:
            w_px = feature.l_width_m * m_to_px
            h_px = feature.l_length_m * m_to_px
        gap = max(8.0, min(18.0, max(w_px, h_px) * 0.25))
        if key == "l_slot_width":
            if is_horizontal_edge:
                p1 = QtCore.QPointF(cx + w_px * 0.5 + gap, cy - h_px * 0.5)
                p2 = QtCore.QPointF(cx + w_px * 0.5 + gap, cy + h_px * 0.5)
                _draw_arrow_line(scene, p1, p2, DIMENSION_Y_GREEN, _fmt_mm(feature.l_width_m), label_offset=QtCore.QPointF(14, 0), vertical_label=True)
            else:
                p1 = QtCore.QPointF(cx - w_px * 0.5, cy + h_px * 0.5 + gap)
                p2 = QtCore.QPointF(cx + w_px * 0.5, cy + h_px * 0.5 + gap)
                _draw_arrow_line(scene, p1, p2, DIMENSION_Y_GREEN, _fmt_mm(feature.l_width_m), label_offset=QtCore.QPointF(0, 12))
        elif key == "l_slot_length":
            if is_horizontal_edge:
                p1 = QtCore.QPointF(cx - w_px * 0.5, cy + h_px * 0.5 + gap)
                p2 = QtCore.QPointF(cx + w_px * 0.5, cy + h_px * 0.5 + gap)
                _draw_arrow_line(scene, p1, p2, DIMENSION_X_RED, _fmt_mm(feature.l_length_m), label_offset=QtCore.QPointF(0, 12))
            else:
                p1 = QtCore.QPointF(cx + w_px * 0.5 + gap, cy - h_px * 0.5)
                p2 = QtCore.QPointF(cx + w_px * 0.5 + gap, cy + h_px * 0.5)
                _draw_arrow_line(scene, p1, p2, DIMENSION_X_RED, _fmt_mm(feature.l_length_m), label_offset=QtCore.QPointF(14, 0), vertical_label=True)
        elif key == "l_slot_track":
            if is_horizontal_edge:
                p1 = QtCore.QPointF(cx - w_px * 0.5, cy)
                p2 = QtCore.QPointF(cx + w_px * 0.5, cy)
                _draw_arrow_line(scene, p1, p2, DIMENSION_Z_BLUE, _fmt_mm(feature.l_track_m), label_offset=QtCore.QPointF(0, -12))
            else:
                p1 = QtCore.QPointF(cx, cy - h_px * 0.5)
                p2 = QtCore.QPointF(cx, cy + h_px * 0.5)
                _draw_arrow_line(scene, p1, p2, DIMENSION_Z_BLUE, _fmt_mm(feature.l_track_m), label_offset=QtCore.QPointF(14, 0), vertical_label=True)


def draw_mount_feature_preview(scene, panel, feature, x_offset_m, y_offset_m, m_to_px, measurement_key: str | None = None):
    cx_m = x_offset_m + (feature.cx_m - panel.gross_rect.x_m)
    cy_m = y_offset_m + (feature.cy_m - panel.gross_rect.y_m)
    cx = cx_m * m_to_px
    cy = cy_m * m_to_px

    pen = QtGui.QPen(QtGui.QColor("#C25B00"))
    pen.setWidth(1)
    brush = QtGui.QBrush(QtCore.Qt.BrushStyle.NoBrush)

    if feature.feature_type == "hole":
        r = feature.diameter_m * 0.5 * m_to_px
        scene.addEllipse(cx - r, cy - r, 2 * r, 2 * r, pen, brush)
        _draw_mount_measurement(scene, feature, cx, cy, m_to_px, measurement_key)
        return

    if feature.feature_type == "slot":
        if feature.side in ("top", "bottom"):
            w_px = feature.slot_l_m * m_to_px
            h_px = feature.slot_w_m * m_to_px
            rx = feature.slot_w_m * 0.5 * m_to_px
        else:
            w_px = feature.slot_w_m * m_to_px
            h_px = feature.slot_l_m * m_to_px
            rx = feature.slot_w_m * 0.5 * m_to_px

        rect = QtCore.QRectF(cx - w_px * 0.5, cy - h_px * 0.5, w_px, h_px)
        path = QtGui.QPainterPath()
        path.addRoundedRect(rect, rx, rx)
        scene.addPath(path, pen, brush)
        _draw_mount_measurement(scene, feature, cx, cy, m_to_px, measurement_key)
        return

    if feature.feature_type == "l_slot":
        ll = feature.l_length_m * m_to_px   # extent of the long arm
        lw = feature.l_width_m  * m_to_px   # depth of the entry arm
        tw = feature.l_track_m  * m_to_px   # track width (stroke of both arms)
        side = feature.side

        if side in ("top", "bottom"):
            # Long arm runs HORIZONTALLY.  Bounding box: ll wide × lw tall.
            hw = ll * 0.5   # horizontal half-extent (long axis)
            hh = lw * 0.5   # vertical half-extent (entry depth)
            if side == "top":
                # Long arm at BOTTOM; entry arm on LEFT going UP (outward).
                pts = [
                    QtCore.QPointF(cx - hw,       cy - hh),   # top-left  (entry exit, outward)
                    QtCore.QPointF(cx - hw + tw,  cy - hh),    # top-right of entry arm
                    QtCore.QPointF(cx - hw + tw,  cy + hh - tw),  # inner elbow
                    QtCore.QPointF(cx + hw,        cy + hh - tw),  # inner right of long arm
                    QtCore.QPointF(cx + hw,        cy + hh),   # bottom-right
                    QtCore.QPointF(cx - hw,        cy + hh),   # bottom-left
                ]
            else:  # bottom
                # Long arm at TOP; entry arm on LEFT going DOWN (outward).
                pts = [
                    QtCore.QPointF(cx - hw,        cy - hh),   # top-left
                    QtCore.QPointF(cx + hw,        cy - hh),   # top-right of long arm
                    QtCore.QPointF(cx + hw,        cy - hh + tw),  # inner right of long arm
                    QtCore.QPointF(cx - hw + tw,   cy - hh + tw),  # inner elbow
                    QtCore.QPointF(cx - hw + tw,   cy + hh),   # bottom-right of entry arm (outward)
                    QtCore.QPointF(cx - hw,        cy + hh),   # bottom-left (outward)
                ]
        else:
            # Long arm runs VERTICALLY.  Bounding box: lw wide × ll tall.
            hw = lw * 0.5   # horizontal half-extent (entry depth)
            hh = ll * 0.5   # vertical half-extent (long axis)
            if side == "right":
                # Long arm UP on LEFT (inner) side; entry arm at BOTTOM going RIGHT (outward).
                pts = [
                    QtCore.QPointF(cx - hw,        cy - hh),   # top-left  (top of long arm)
                    QtCore.QPointF(cx - hw + tw,   cy - hh),   # top-right of long arm
                    QtCore.QPointF(cx - hw + tw,   cy + hh - tw),  # inner elbow
                    QtCore.QPointF(cx + hw,         cy + hh - tw),  # inner right of entry arm
                    QtCore.QPointF(cx + hw,         cy + hh),   # bottom-right (outward)
                    QtCore.QPointF(cx - hw,         cy + hh),   # bottom-left
                ]
            else:  # left
                # Long arm UP on RIGHT (inner) side; entry arm at BOTTOM going LEFT (outward).
                pts = [
                    QtCore.QPointF(cx + hw - tw,   cy - hh),   # top-left of long arm
                    QtCore.QPointF(cx + hw,         cy - hh),   # top-right (top of long arm)
                    QtCore.QPointF(cx + hw,         cy + hh),   # bottom-right
                    QtCore.QPointF(cx - hw,         cy + hh),   # bottom-left (outward)
                    QtCore.QPointF(cx - hw,         cy + hh - tw),  # inner left of entry arm
                    QtCore.QPointF(cx + hw - tw,    cy + hh - tw),  # inner elbow
                ]

        fill_brush = QtGui.QBrush(QtGui.QColor(194, 91, 0, 70))
        scene.addPolygon(QtGui.QPolygonF(pts), pen, fill_brush)
        _draw_mount_measurement(scene, feature, cx, cy, m_to_px, measurement_key)
        return

    if feature.side in ("top", "bottom"):
        w_px = feature.tab_w_m * m_to_px
        h_px = feature.tab_h_m * m_to_px
    else:
        w_px = feature.tab_h_m * m_to_px
        h_px = feature.tab_w_m * m_to_px

    fill_brush = QtGui.QBrush(QtGui.QColor(250, 165, 80, 70))
    scene.addRect(cx - w_px * 0.5, cy - h_px * 0.5, w_px, h_px, pen, fill_brush)
    _draw_mount_measurement(scene, feature, cx, cy, m_to_px, measurement_key)

