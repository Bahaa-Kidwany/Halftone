from __future__ import annotations

import math

from PySide6 import QtCore, QtGui, QtWidgets

from panels import panel_outer_relief_profile_local

from .shape_drawer import (
    draw_mount_feature_preview,
    draw_shape_item,
    draw_shape_on_painter,
    _regular_polygon_points,
    _star_points,
)


class PanelHalftoneItem(QtWidgets.QGraphicsItem):
    def __init__(self, shapes: list, parent=None):
        super().__init__(parent)
        self.shapes = shapes  # list of tuples: (shape_type, cx, cy, half, color)
        
        # Enable device-coordinate caching to make panning, cursor movement, and hovering instant
        self.setCacheMode(QtWidgets.QGraphicsItem.CacheMode.DeviceCoordinateCache)
        
        if not shapes:
            self._bounds = QtCore.QRectF()
            return
        
        # Compute bounds that strictly contain all shapes
        min_x = min(s[1] - s[3] for s in shapes)
        max_x = max(s[1] + s[3] for s in shapes)
        min_y = min(s[2] - s[3] for s in shapes)
        max_y = max(s[2] + s[3] for s in shapes)
        pad = 2.0
        self._bounds = QtCore.QRectF(min_x - pad, min_y - pad, max_x - min_x + 2.0 * pad, max_y - min_y + 2.0 * pad)

        # Pre-construct points grouped by color for fast zoomed-out rendering
        self.points_by_color = {}
        self.color_by_name = {}
        for shape_type, cx, cy, half, color in shapes:
            qcolor = QtGui.QColor(color)
            color_name = qcolor.name()
            if color_name not in self.points_by_color:
                self.points_by_color[color_name] = QtGui.QPolygonF()
                self.color_by_name[color_name] = qcolor
            self.points_by_color[color_name].append(QtCore.QPointF(cx, cy))

    def boundingRect(self) -> QtCore.QRectF:
        return self._bounds

    def paint(self, painter: QtGui.QPainter, option: QtWidgets.QStyleOptionGraphicsItem, widget=None) -> None:
        lod = 1.0
        if option is not None:
            try:
                lod = option.levelOfDetail
            except AttributeError:
                pass
        if lod <= 0.0:
            transform = painter.transform()
            lod = math.hypot(transform.m11(), transform.m12())
        if lod <= 0.0:
            lod = 1.0
            
        # When zoomed out (LOD < 0.2), draw all points at once in a single C++ call (extremely fast!)
        if lod < 0.2:
            for color_name, points_poly in self.points_by_color.items():
                painter.setPen(self.color_by_name[color_name])
                painter.drawPoints(points_poly)
            return
            
        for shape_type, cx, cy, half, color in self.shapes:
            screen_size = half * lod
            
            # Draw as a single pixel point if the shape is very small on screen
            if screen_size < 1.5:
                painter.setPen(color)
                painter.drawPoint(QtCore.QPointF(cx, cy))
                continue
            
            painter.setPen(color)
            painter.setBrush(QtGui.QBrush(color))
            
            if shape_type == "square":
                painter.drawRect(QtCore.QRectF(cx - half, cy - half, 2.0 * half, 2.0 * half))
            elif shape_type == "diamond":
                pts = [
                    QtCore.QPointF(cx, cy - half),
                    QtCore.QPointF(cx + half, cy),
                    QtCore.QPointF(cx, cy + half),
                    QtCore.QPointF(cx - half, cy),
                ]
                painter.drawPolygon(QtGui.QPolygonF(pts))
            elif shape_type == "triangle":
                pts = [
                    QtCore.QPointF(cx, cy - half),
                    QtCore.QPointF(cx - half, cy + half),
                    QtCore.QPointF(cx + half, cy + half),
                ]
                painter.drawPolygon(QtGui.QPolygonF(pts))
            elif shape_type == "hexagon":
                pts = _regular_polygon_points(cx, cy, half, 6, rotation_rad=-math.pi / 6.0)
                painter.drawPolygon(QtGui.QPolygonF(pts))
            elif shape_type == "star":
                pts = _star_points(cx, cy, half, half * 0.45, 5)
                painter.drawPolygon(QtGui.QPolygonF(pts))
            else:
                painter.drawEllipse(QtCore.QRectF(cx - half, cy - half, 2.0 * half, 2.0 * half))



def draw_panel(
    scene,
    panel,
    *,
    x_offset_m: float,
    y_offset_m: float,
    m_to_px: float,
    render_mode: str,
    palette,
    min_mm: float,
    max_mm: float,
    size_step_mm: float,
    bin_counts: list[int],
    discrete_counts: dict[float, int],
    view_mode: str,
    size_mode_name: str,
    size_to_bin_color_fn,
    draw_shapes: bool = True,
    show_blue_lines: bool = True,
    mount_measurement_feature=None,
    mount_measurement_key: str | None = None,
):
    if view_mode == "Sheet":
        nx_m = x_offset_m
        ny_m = y_offset_m
        nw_m = panel.net_rect.w_m
        nh_m = panel.net_rect.h_m

        nx = nx_m * m_to_px
        ny = ny_m * m_to_px
        nw = nw_m * m_to_px
        nh = nh_m * m_to_px

        if show_blue_lines:
            # Draw bold glowing electric blue lines that stay visible when zooming out (using cosmetic pen)
            glow_pen = QtGui.QPen(QtGui.QColor(0, 80, 255, 60)) # Bright blue transparent glow
            glow_pen.setWidthF(12.0)
            glow_pen.setCosmetic(True)
            scene.addRect(nx, ny, nw, nh, pen=glow_pen)

            solid_pen = QtGui.QPen(QtGui.QColor(0, 100, 255, 255)) # Solid bright royal/electric blue
            solid_pen.setWidthF(3.0)
            solid_pen.setCosmetic(True)
            scene.addRect(nx, ny, nw, nh, pen=solid_pen)

        shapes_to_draw = []
        for shape in panel.shapes if draw_shapes else ():
            cx_m = x_offset_m + (shape.x_m - panel.net_rect.x_m)
            cy_m = y_offset_m + (shape.y_m - panel.net_rect.y_m)
            half_m = shape.size_m / 2.0
            cx = cx_m * m_to_px
            cy = cy_m * m_to_px
            half = half_m * m_to_px
            st = shape.shape_type.lower()

            if render_mode == size_mode_name:
                d_mm = shape.size_m * 1000.0
                if size_step_mm > 0:
                    snapped = min_mm + round((d_mm - min_mm) / size_step_mm) * size_step_mm
                    snapped = max(min_mm, min(max_mm, snapped))
                    snapped = round(snapped, 3)
                    discrete_counts[snapped] = discrete_counts.get(snapped, 0) + 1
                    color, _ = size_to_bin_color_fn(snapped, min_mm, max_mm, palette)
                else:
                    color, bin_idx = size_to_bin_color_fn(d_mm, min_mm, max_mm, palette)
                    bin_counts[bin_idx] += 1
            else:
                color = QtCore.Qt.GlobalColor.black

            shapes_to_draw.append((st, cx, cy, half, color))

        if shapes_to_draw:
            halftone_item = PanelHalftoneItem(shapes_to_draw)
            scene.addItem(halftone_item)

    else:
        # Facade View
        outer_pts = panel_outer_relief_profile_local(panel)
        poly = QtGui.QPolygonF(
            [
                QtCore.QPointF((x_offset_m + x_m) * m_to_px, (y_offset_m + y_m) * m_to_px)
                for x_m, y_m in outer_pts
            ]
        )
        scene.addPolygon(
            poly,
            pen=QtGui.QPen(QtCore.Qt.GlobalColor.black),
            brush=QtGui.QBrush(QtCore.Qt.BrushStyle.NoBrush),
        )

        nx_m = x_offset_m + (panel.net_rect.x_m - panel.gross_rect.x_m)
        ny_m = y_offset_m + (panel.net_rect.y_m - panel.gross_rect.y_m)
        nw_m = panel.net_rect.w_m
        nh_m = panel.net_rect.h_m

        nx = nx_m * m_to_px
        ny = ny_m * m_to_px
        nw = nw_m * m_to_px
        nh = nh_m * m_to_px

        if show_blue_lines:
            scene.addRect(
                nx, ny, nw, nh,
                pen=QtGui.QPen(QtCore.Qt.GlobalColor.blue)
            )

        shapes_to_draw = []
        for shape in panel.shapes if draw_shapes else ():
            cx_m = x_offset_m + (shape.x_m - panel.gross_rect.x_m)
            cy_m = y_offset_m + (shape.y_m - panel.gross_rect.y_m)
            half_m = shape.size_m / 2.0
            cx = cx_m * m_to_px
            cy = cy_m * m_to_px
            half = half_m * m_to_px
            st = shape.shape_type.lower()

            if render_mode == size_mode_name:
                d_mm = shape.size_m * 1000.0
                if size_step_mm > 0:
                    snapped = min_mm + round((d_mm - min_mm) / size_step_mm) * size_step_mm
                    snapped = max(min_mm, min(max_mm, snapped))
                    snapped = round(snapped, 3)
                    discrete_counts[snapped] = discrete_counts.get(snapped, 0) + 1
                    color, _ = size_to_bin_color_fn(snapped, min_mm, max_mm, palette)
                else:
                    color, bin_idx = size_to_bin_color_fn(d_mm, min_mm, max_mm, palette)
                    bin_counts[bin_idx] += 1
            else:
                color = QtCore.Qt.GlobalColor.black

            shapes_to_draw.append((st, cx, cy, half, color))

        if shapes_to_draw:
            halftone_item = PanelHalftoneItem(shapes_to_draw)
            scene.addItem(halftone_item)

        for feature in panel.mount_features:
            measurement_key = mount_measurement_key if feature is mount_measurement_feature else None
            draw_mount_feature_preview(
                scene,
                panel,
                feature,
                x_offset_m,
                y_offset_m,
                m_to_px,
                measurement_key,
            )

        if panel.mount_mark is not None:
            mx_m = x_offset_m + (panel.mount_mark.x_m - panel.gross_rect.x_m)
            my_m = y_offset_m + (panel.mount_mark.y_m - panel.gross_rect.y_m)
            mark_item = scene.addText(panel.mount_mark.text)
            font = mark_item.font()
            px_size = max(7, int(round(panel.mount_mark.text_size_m * m_to_px * 0.35)))
            font.setPointSize(px_size)
            mark_item.setFont(font)
            mark_item.setDefaultTextColor(QtGui.QColor("#8A2BE2"))
            mark_item.setPos(mx_m * m_to_px, my_m * m_to_px)



