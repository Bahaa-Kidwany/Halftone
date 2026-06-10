from __future__ import annotations

import math

from PySide6 import QtCore, QtGui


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


def draw_mount_feature_preview(scene, panel, feature, x_offset_m, y_offset_m, m_to_px):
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
        return

    if feature.side in ("top", "bottom"):
        w_px = feature.tab_w_m * m_to_px
        h_px = feature.tab_h_m * m_to_px
    else:
        w_px = feature.tab_h_m * m_to_px
        h_px = feature.tab_w_m * m_to_px

    fill_brush = QtGui.QBrush(QtGui.QColor(250, 165, 80, 70))
    scene.addRect(cx - w_px * 0.5, cy - h_px * 0.5, w_px, h_px, pen, fill_brush)

