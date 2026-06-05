from __future__ import annotations

from typing import Any

from panels import PanelGrid

from app_ui.app.render.legend_drawer import draw_size_legend
from app_ui.app.render.palette import build_palette_40, size_to_bin_color
from app_ui.app.render.panel_drawer import draw_panel
from app_ui.constants import SIZE_VIEW_MODE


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
        )

    def _render_preview_scene(self, panels: list, grid: PanelGrid, cfg: Any) -> None:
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
            )

        layout_w_m = max(0.0, (grid.cols * pw) + max(0, grid.cols - 1) * spacing_m)
        layout_h_m = max(0.0, (grid.rows * ph) + max(0, grid.rows - 1) * spacing_m)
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

        self.status_selection.setText(f"Selection: {sum(len(p.shapes) for p in panels)}")
        self.fit_preview()
        self._on_preview_zoom_changed(float(self.preview_view.transform().m11()))

