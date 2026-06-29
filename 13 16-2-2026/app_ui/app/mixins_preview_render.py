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


RASTER_FALLBACK_HOLE_THRESHOLD = 120_000
DENSE_PREVIEW_MAX_RASTER_DIM = 4096


class PreviewRenderMixin:
    def _compute_preview_layout_offsets(
        self,
        panels: list,
        grid: PanelGrid,
        *,
        spacing_m: float,
        view_mode: str,
    ) -> tuple[dict[tuple[int, int], tuple[float, float]], float, float]:
        if str(view_mode) != "Sheet":
            pw = panels[0].gross_rect.w_m if panels else grid.panel_size_gross_m.width_m
            ph = panels[0].gross_rect.h_m if panels else grid.panel_size_gross_m.height_m
            offsets = {
                (int(panel.row), int(panel.col)): (
                    int(panel.col) * (pw + spacing_m),
                    int(panel.row) * (ph + spacing_m),
                )
                for panel in panels
            }
            layout_w_m = max(0.0, (grid.cols * pw) + max(0, grid.cols - 1) * spacing_m)
            layout_h_m = max(0.0, (grid.rows * ph) + max(0, grid.rows - 1) * spacing_m)
            return offsets, layout_w_m, layout_h_m

        cols = sorted({int(panel.col) for panel in panels})
        rows = sorted({int(panel.row) for panel in panels})
        col_widths = {
            col: max(
                (max(0.0, float(panel.gross_rect.w_m)) for panel in panels if int(panel.col) == col),
                default=0.0,
            )
            for col in cols
        }
        row_heights = {
            row: max(
                (max(0.0, float(panel.gross_rect.h_m)) for panel in panels if int(panel.row) == row),
                default=0.0,
            )
            for row in rows
        }

        col_origins: dict[int, float] = {}
        row_origins: dict[int, float] = {}
        x_acc = 0.0
        for col in cols:
            col_origins[col] = x_acc
            x_acc += col_widths[col]
        y_acc = 0.0
        for row in rows:
            row_origins[row] = y_acc
            y_acc += row_heights[row]

        offsets = {
            (int(panel.row), int(panel.col)): (
                float(col_origins.get(int(panel.col), 0.0)),
                float(row_origins.get(int(panel.row), 0.0)),
            )
            for panel in panels
        }
        return offsets, float(x_acc), float(y_acc)

    def _capture_preview_view_state(self) -> tuple[QtGui.QTransform, QtCore.QPointF] | None:
        view = getattr(self, "preview_view", None)
        scene = getattr(self, "preview_scene", None)
        if view is None or scene is None or scene.itemsBoundingRect().isNull():
            return None
        viewport = view.viewport()
        if viewport is None:
            return None
        center = view.mapToScene(viewport.rect().center())
        return QtGui.QTransform(view.transform()), QtCore.QPointF(center)

    def _restore_preview_view_state(
        self,
        state: tuple[QtGui.QTransform, QtCore.QPointF] | None,
    ) -> bool:
        if state is None:
            return False
        view = getattr(self, "preview_view", None)
        if view is None:
            return False
        transform, center = state
        view.setTransform(transform)
        view.centerOn(center)
        return True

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
        mount_measurement_feature=None,
        mount_measurement_key: str | None = None,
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
            mount_measurement_feature=mount_measurement_feature,
            mount_measurement_key=mount_measurement_key,
        )

    def _mount_feature_scene_rect(self, panel, feature, x_offset_m: float, y_offset_m: float, m_to_px: float) -> QtCore.QRectF:
        cx_m = x_offset_m + (feature.cx_m - panel.gross_rect.x_m)
        cy_m = y_offset_m + (feature.cy_m - panel.gross_rect.y_m)
        if feature.feature_type == "hole":
            w_m = h_m = max(1e-6, feature.diameter_m)
        elif feature.feature_type == "slot":
            if feature.side in ("top", "bottom"):
                w_m = feature.slot_l_m
                h_m = feature.slot_w_m
            else:
                w_m = feature.slot_w_m
                h_m = feature.slot_l_m
        elif feature.feature_type == "l_slot":
            if feature.side in ("top", "bottom"):
                w_m = feature.l_length_m
                h_m = feature.l_width_m
            else:
                w_m = feature.l_width_m
                h_m = feature.l_length_m
        else:
            if feature.side in ("top", "bottom"):
                w_m = feature.tab_w_m
                h_m = feature.tab_h_m
            else:
                w_m = feature.tab_h_m
                h_m = feature.tab_w_m
        w_px = max(8.0, w_m * m_to_px)
        h_px = max(8.0, h_m * m_to_px)
        return QtCore.QRectF(
            (cx_m * m_to_px) - (w_px * 0.5),
            (cy_m * m_to_px) - (h_px * 0.5),
            w_px,
            h_px,
        )

    def _mounting_focus_feature_type(self, measurement_key: str | None) -> str | None:
        key = str(measurement_key or "")
        if key.startswith("hole_"):
            return "hole"
        if key.startswith("slot_"):
            return "slot"
        if key.startswith("tab_"):
            return "tab"
        if key.startswith("l_slot_"):
            return "l_slot"
        return None

    def _find_mounting_focus_target(
        self,
        panels: list,
        *,
        panel_offsets_m: dict[tuple[int, int], tuple[float, float]],
        layout_w_m: float,
        layout_h_m: float,
        m_to_px: float,
    ):
        request = getattr(self, "_mounting_focus_request", None)
        if not request:
            return None, None, QtCore.QRectF()
        axis = str(request.get("axis", "any"))
        measurement_key = request.get("measurement")
        wanted_type = self._mounting_focus_feature_type(measurement_key)
        center_x = layout_w_m * m_to_px * 0.5
        center_y = layout_h_m * m_to_px * 0.5
        side_sets = {
            "v": {"left", "right"},
            "h": {"top", "bottom"},
            "any": {"left", "right", "top", "bottom"},
        }
        allowed_sides = side_sets.get(axis, side_sets["any"])

        best = None
        for panel in panels:
            x_offset_m, y_offset_m = panel_offsets_m.get(
                (int(panel.row), int(panel.col)),
                (0.0, 0.0),
            )
            for feature in panel.mount_features:
                if feature.side not in allowed_sides:
                    continue
                if wanted_type is not None and feature.feature_type != wanted_type:
                    continue
                rect = self._mount_feature_scene_rect(panel, feature, x_offset_m, y_offset_m, m_to_px)
                feature_center = rect.center()
                dist2 = (feature_center.x() - center_x) ** 2 + (feature_center.y() - center_y) ** 2
                candidate = (dist2, panel, feature, rect)
                if best is None or candidate[0] < best[0]:
                    best = candidate

        if best is not None:
            return best[1], best[2], best[3]
        return None, None, QtCore.QRectF()

    def _focus_preview_on_mount_rect(self, rect: QtCore.QRectF) -> bool:
        if rect.isNull():
            return False
        view = getattr(self, "preview_view", None)
        if view is None:
            return False
        pad = max(90.0, max(rect.width(), rect.height()) * 5.0)
        target = rect.adjusted(-pad, -pad, pad, pad)
        self.preview_scene.setSceneRect(self.preview_scene.itemsBoundingRect().adjusted(-20, -20, 20, 20))
        view.fitInView(target, QtCore.Qt.AspectRatioMode.KeepAspectRatio)
        view.centerOn(rect.center())
        self._on_preview_zoom_changed(float(view.transform().m11()))
        return True

    def _draw_dense_hole_overlay(
        self,
        panels,
        *,
        panel_offsets_m,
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
                x_offset_m, y_offset_m = panel_offsets_m.get(
                    (int(panel.row), int(panel.col)),
                    (0.0, 0.0),
                )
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
                    elif st in {"hexagon", "star"}:
                        from app_ui.app.render.shape_drawer import _regular_polygon_points, _star_points

                        if st == "hexagon":
                            points = _regular_polygon_points(cx, cy, half, 6, rotation_rad=-math.pi / 6.0)
                        else:
                            points = _star_points(cx, cy, half, half * 0.45, 5)
                        painter.drawPolygon(QtGui.QPolygonF(points))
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

        had_existing_items = not self.preview_scene.itemsBoundingRect().isNull()
        previous_view_state = self._capture_preview_view_state() if had_existing_items else None
        self.preview_scene.clear()

        m_to_px = self.PREVIEW_SCALE
        # Preview both facade and sheet as contiguous layouts. In sheet view we
        # intentionally suppress the mounted/panelized spacing so the user sees
        # the final blank as one continuous piece.
        spacing_m = 0.0
        view_mode = str(cfg_data.get("view_mode", getattr(self, "view_mode", "")))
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
        dense_render = total_holes >= RASTER_FALLBACK_HOLE_THRESHOLD

        panel_offsets_m, layout_w_m, layout_h_m = self._compute_preview_layout_offsets(
            panels,
            grid,
            spacing_m=spacing_m,
            view_mode=view_mode,
        )
        focus_panel, focus_feature, focus_rect = self._find_mounting_focus_target(
            panels,
            panel_offsets_m=panel_offsets_m,
            layout_w_m=layout_w_m,
            layout_h_m=layout_h_m,
            m_to_px=m_to_px,
        )
        focus_request = getattr(self, "_mounting_focus_request", None) or {}
        active_measurement_key = focus_request.get("measurement") if focus_feature is not None else None
        if dense_render:
            self._draw_dense_hole_overlay(
                panels,
                panel_offsets_m=panel_offsets_m,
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
            x_offset_m, y_offset_m = panel_offsets_m.get(
                (int(panel.row), int(panel.col)),
                (0.0, 0.0),
            )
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
                mount_measurement_feature=focus_feature if panel is focus_panel else None,
                mount_measurement_key=active_measurement_key,
            )

        outline_pen = QtGui.QPen(QtGui.QColor("#6B7280"))
        outline_pen.setWidthF(1.5)
        outline_pen.setStyle(
            QtCore.Qt.PenStyle.SolidLine
            if view_mode == "Sheet"
            else QtCore.Qt.PenStyle.DashLine
        )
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

        scene_rect = self.preview_scene.itemsBoundingRect()
        if not scene_rect.isNull():
            self.preview_scene.setSceneRect(scene_rect.adjusted(-20, -20, 20, 20))

        self.status_selection.setText(f"Holes: {total_holes}")
        restored = False
        did_mount_focus = False
        if focus_feature is not None:
            did_mount_focus = self._focus_preview_on_mount_rect(focus_rect)
            self._mounting_focus_request = None
        if had_existing_items and not did_mount_focus:
            restored = self._restore_preview_view_state(previous_view_state)
        if getattr(self, "_preview_auto_fit_enabled", True) and not had_existing_items and not did_mount_focus:
            self.fit_preview()
        elif restored:
            self._on_preview_zoom_changed(float(self.preview_view.transform().m11()))
        self._on_preview_zoom_changed(float(self.preview_view.transform().m11()))
        self._last_preview_render_ms = (time.perf_counter() - started) * 1000.0
        self._last_preview_render_mode = "raster_fallback" if dense_render else "vector"

