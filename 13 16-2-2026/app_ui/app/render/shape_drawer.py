from __future__ import annotations

from PySide6 import QtCore, QtGui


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

    if feature.side in ("top", "bottom"):
        w_px = feature.tab_w_m * m_to_px
        h_px = feature.tab_h_m * m_to_px
    else:
        w_px = feature.tab_h_m * m_to_px
        h_px = feature.tab_w_m * m_to_px

    fill_brush = QtGui.QBrush(QtGui.QColor(250, 165, 80, 70))
    scene.addRect(cx - w_px * 0.5, cy - h_px * 0.5, w_px, h_px, pen, fill_brush)

