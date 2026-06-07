from __future__ import annotations

import math
import time
from typing import Any

from PySide6 import QtCore, QtGui

from panels import PanelGrid

from app_ui.app.render.legend_drawer import draw_size_legend
from app_ui.app.render.palette import build_palette_40, size_to_bin_color
from app_ui.app.render.panel_drawer import draw_panel
from app_ui.constants import SIZE_VIEW_MODE


DENSE_PREVIEW_HOLE_THRESHOLD = 20_000
DENSE_PREVIEW_MAX_RASTER_DIM = 4096


class PreviewRenderMixin:
    def _build_palette_40(self, n: int = 40):
        return build_palette_40(n)

    def _size_to_bin_color(self, d_mm: float, min_mm: float, max_mm: float, palette):
        return size_to_bin_color(d_mm, min_mm, max_mm, palette)

    def _draw_shape_item(self, st, cx, cy, half, pen, brush):
        from app_ui.app.render.shape_drawer import draw_shape_item

        draw_shape_item(self.preview_scene, st, cx, cy, half, pen, brush)

    def _draw_mount_feature_preview(self, panel, feature, x_offset_m, y_offset_m, m_to_px):
        from app_ui.app.render.shape_drawer import draw_mount_feature_preview

        draw_mount_feature_preview(
            self.preview_scene,
            panel,
            feature,
            x_offset_m,
            y_offset_m,
            m_to_px,
        )

    def _draw_panel_preview(
        self,
        panel,
        x_offset_m,
        y_offset_m,
        m_to_px,
        render_mode,
        palette,
        min_mm,
        max_mm,
        size_step_mm,
        bin_counts,
        discrete_counts,
        draw_shapes=True,
    ):
        draw_panel(
            self.preview_scene,
            panel,
            x_offset_m=x_offset_m,
            y_offset_m=y_offset_m,
            m_to_px=m_to_px,
            render_mode=render_mode,
            palette=palette,
            min_mm=min_mm,
            max_mm=max_mm,
            size_step_mm=size_step_mm,
            bin_counts=bin_counts,
            discrete_counts=discrete_counts,
            view_mode=self.view_mode,
            size_mode_name=SIZE_VIEW_MODE,
            size_to_bin_color_fn=self._size_to_bin_color,
            draw_shapes=draw_shapes,
        )

    def _draw_dense_hole_overlay(
        self,
        panels,
        *,
        pw,
        ph,
        spacing_m,
        layout_w_m,
        layout_h_m,
        render_mode,
        palette,
        min_mm,
        max_mm,
        size_step_mm,
        bin_counts,
        discrete_counts,
    ) -> None:
        max_extent_m = max(layout_w_m, layout_h_m, 1e-9)
        raster_scale = min(
            float(self.PREVIEW_SCALE),
            float(DENSE_PREVIEW_MAX_RASTER_DIM) / max_extent_m,
        )
        width = max(1, int(math.ceil(layout_w_m * raster_scale)))
        height = max(1, int(math.ceil(layout_h_m * raster_scale)))

        image = QtGui.QImage(
            width,
            height,
            QtGui.QImage.Format.Format_ARGB32_Premultiplied,
        )
        image.fill(QtCore.Qt.GlobalColor.transparent)
        painter = QtGui.QPainter(image)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)

        try:
            for panel in panels:
                x_offset_m = panel.col * (pw + spacing_m)
                y_offset_m = panel.row * (ph + spacing_m)
                for shape in panel.shapes:
                    cx_m = x_offset_m + (shape.x_m - panel.gross_rect.x_m)
                    cy_m = y_offset_m + (shape.y_m - panel.gross_rect.y_m)
                    half = shape.size_m * 0.5 * raster_scale
                    cx = cx_m * raster_scale
                    cy = cy_m * raster_scale
                    st = shape.shape_type.lower()

                    if render_mode == SIZE_VIEW_MODE:
                        d_mm = shape.size_m * 1000.0
                        if size_step_mm > 0:
                            snapped = min_mm + round((d_mm - min_mm) / size_step_mm) * size_step_mm
                            snapped = round(max(min_mm, min(max_mm, snapped)), 3)
                            discrete_counts[snapped] = discrete_counts.get(snapped, 0) + 1
                            color, _ = self._size_to_bin_color(
                                snapped,
                                min_mm,
                                max_mm,
                                palette,
                            )
                        else:
                            color, bin_idx = self._size_to_bin_color(
                                d_mm,
                                min_mm,
                                max_mm,
                                palette,
                            )
                            bin_counts[bin_idx] += 1
                    else:
                        color = QtCore.Qt.GlobalColor.black

                    painter.setPen(QtGui.QPen(color))
                    painter.setBrush(QtGui.QBrush(color))
                    if st == "square":
                        painter.drawRect(QtCore.QRectF(cx - half, cy - half, 2 * half, 2 * half))
                    elif st == "diamond":
                        painter.drawPolygon(
                            QtGui.QPolygonF(
                                [
                                    QtCore.QPointF(cx, cy - half),
                                    QtCore.QPointF(cx + half, cy),
                                    QtCore.QPointF(cx, cy + half),
                                    QtCore.QPointF(cx - half, cy),
                                ]
                            )
                        )
                    elif st == "triangle":
                        painter.drawPolygon(
                            QtGui.QPolygonF(
                                [
                                    QtCore.QPointF(cx, cy - half),
                                    QtCore.QPointF(cx - half, cy + half),
                                    QtCore.QPointF(cx + half, cy + half),
                                ]
                            )
                        )
                    else:
                        painter.drawEllipse(QtCore.QRectF(cx - half, cy - half, 2 * half, 2 * half))
        finally:
            painter.end()

        overlay = self.preview_scene.addPixmap(QtGui.QPixmap.fromImage(image))
        overlay.setScale(float(self.PREVIEW_SCALE) / raster_scale)
        overlay.setZValue(-1.0)

    def _render_preview_scene(self, panels: list, grid: PanelGrid, cfg: Any) -> None:
        started = time.perf_counter()
        if hasattr(cfg, "as_dict"):
            cfg_data = cfg.as_dict()
        elif isinstance(cfg, dict):
            cfg_data = cfg
        else:
            cfg_data = vars(cfg)

        self.preview_scene.clear()

        pw = grid.panel_size_gross_m.width_m
        ph = grid.panel_size_gross_m.height_m
        m_to_px = self.PREVIEW_SCALE
        spacing_m = 0.0 if cfg_data["view_mode"] == "Facade" else float(cfg_data["spacing_m"])
        render_mode = str(cfg_data["render_mode"])

        palette = self._build_palette_40(40)
        min_mm_ui = float(cfg_data["min_size_mm"])
        max_mm_ui = float(cfg_data["max_size_mm"])
        if max_mm_ui <= min_mm_ui:
            min_mm_ui, max_mm_ui = 0.0, 1.0
        size_step_mm = float(cfg_data["size_step_mm"])

        bin_counts = [0] * len(palette)
        discrete_counts: dict[float, int] = {}
        total_holes = sum(len(panel.shapes) for panel in panels)
        dense_render = total_holes >= DENSE_PREVIEW_HOLE_THRESHOLD

        layout_w_m = max(0.0, (grid.cols * pw) + max(0, grid.cols - 1) * spacing_m)
        layout_h_m = max(0.0, (grid.rows * ph) + max(0, grid.rows - 1) * spacing_m)
        if dense_render:
            self._draw_dense_hole_overlay(
                panels,
                pw=pw,
                ph=ph,
                spacing_m=spacing_m,
                layout_w_m=layout_w_m,
                layout_h_m=layout_h_m,
                render_mode=render_mode,
                palette=palette,
                min_mm=min_mm_ui,
                max_mm=max_mm_ui,
                size_step_mm=size_step_mm,
                bin_counts=bin_counts,
                discrete_counts=discrete_counts,
            )

        for panel in panels:
            x_offset_m = panel.col * (pw + spacing_m)
            y_offset_m = panel.row * (ph + spacing_m)
            self._draw_panel_preview(
                panel,
                x_offset_m,
                y_offset_m,
                m_to_px,
                render_mode,
                palette,
                min_mm_ui,
                max_mm_ui,
                size_step_mm,
                bin_counts,
                discrete_counts,
                draw_shapes=not dense_render,
            )

        outline_pen = QtGui.QPen(QtGui.QColor("#6B7280"))
        outline_pen.setWidthF(1.5)
        outline_pen.setStyle(QtCore.Qt.PenStyle.DashLine)
        self.preview_scene.addRect(
            0.0,
            0.0,
            layout_w_m * m_to_px,
            layout_h_m * m_to_px,
            pen=outline_pen,
            brush=QtGui.QBrush(QtCore.Qt.BrushStyle.NoBrush),
        )

        draw_size_legend(
            self.preview_scene,
            render_mode=render_mode,
            size_mode_name=SIZE_VIEW_MODE,
            size_step_mm=size_step_mm,
            discrete_counts=discrete_counts,
            bin_counts=bin_counts,
            palette=palette,
            min_mm_ui=min_mm_ui,
            max_mm_ui=max_mm_ui,
            size_to_bin_color_fn=self._size_to_bin_color,
        )

        self.status_selection.setText(f"Holes: {total_holes}")
        if getattr(self, "_preview_auto_fit_enabled", True):
            self.fit_preview()
        self._on_preview_zoom_changed(float(self.preview_view.transform().m11()))
        self._last_preview_render_ms = (time.perf_counter() - started) * 1000.0
        self._last_preview_render_mode = "raster" if dense_render else "vector"

