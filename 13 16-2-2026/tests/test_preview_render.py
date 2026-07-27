from __future__ import annotations

from types import SimpleNamespace

from PySide6 import QtCore, QtGui, QtWidgets

from app_ui.app.mixins_preview_render import PreviewRenderMixin
from panels import PanelData, PanelGrid, PanelSize, RectM, HalftoneShape


class _Label:
    def __init__(self) -> None:
        self.text = ""

    def setText(self, text: str) -> None:
        self.text = text


class _PreviewView:
    def __init__(self) -> None:
        self._transform = QtGui.QTransform()
        self._center = None

    def transform(self) -> QtGui.QTransform:
        return QtGui.QTransform(self._transform)

    def setTransform(self, transform: QtGui.QTransform) -> None:
        self._transform = QtGui.QTransform(transform)

    def centerOn(self, center) -> None:
        self._center = center

    def mapToScene(self, point) -> QtCore.QPointF:
        return QtCore.QPointF(point)

    class _Viewport:
        class _Rect:
            def center(self):
                return QtCore.QPoint(10, 10)

        def rect(self):
            return self._Rect()

    def viewport(self):
        return self._Viewport()


class _PreviewHarness(PreviewRenderMixin):
    def __init__(self) -> None:
        self.preview_scene = QtWidgets.QGraphicsScene()
        self.preview_view = _PreviewView()
        self.status_selection = _Label()
        self.view_mode = "Facade"
        self.PREVIEW_SCALE = 1500.0
        self._preview_auto_fit_enabled = False
        self.fit_calls = 0

    def fit_preview(self) -> None:
        self.fit_calls += 1

    def _on_preview_zoom_changed(self, _zoom: float) -> None:
        pass


def _panel_with_shape(shape_type: str) -> PanelData:
    gross = RectM(0.0, 0.0, 1.0, 1.0)
    net = RectM(0.1, 0.1, 0.8, 0.8)
    return PanelData(
        row=0,
        col=0,
        gross_rect=gross,
        net_rect=net,
        shapes=[HalftoneShape(0.5, 0.5, 0.2, shape_type)],
        mount_features=[],
        mount_mark=None,
    )


def test_default_preview_path_uses_vector_rendering_for_star_and_hexagon():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    _ = app  # keep QApplication alive for the scene

    harness = _PreviewHarness()
    grid = PanelGrid(rows=1, cols=1, panel_size_gross_m=PanelSize(1.0, 1.0))
    cfg = SimpleNamespace(
        min_size_mm=3.0,
        max_size_mm=20.0,
        size_step_mm=0.0,
        view_mode="Facade",
        spacing_m=0.0,
        render_mode="Normal",
    )

    harness._render_preview_scene(
        [_panel_with_shape("hexagon"), _panel_with_shape("star")],
        grid,
        cfg,
    )

    assert harness._last_preview_render_mode == "vector"


def test_existing_zoom_is_preserved_on_settings_refresh():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    _ = app

    harness = _PreviewHarness()
    harness._preview_auto_fit_enabled = True
    grid = PanelGrid(rows=1, cols=1, panel_size_gross_m=PanelSize(1.0, 1.0))
    cfg = SimpleNamespace(
        min_size_mm=3.0,
        max_size_mm=20.0,
        size_step_mm=0.0,
        view_mode="Facade",
        spacing_m=0.0,
        render_mode="Normal",
    )

    harness._render_preview_scene([_panel_with_shape("hexagon")], grid, cfg)
    assert harness.fit_calls == 1

    harness.preview_view.setTransform(QtGui.QTransform().scale(2.0, 2.0))
    harness._render_preview_scene([_panel_with_shape("star")], grid, cfg)

    assert harness.fit_calls == 1
    assert abs(harness.preview_view.transform().m11() - 2.0) < 1e-9


def test_preview_offsets_use_gross_dimensions():
    harness = _PreviewHarness()
    p0 = PanelData(
        row=0,
        col=0,
        gross_rect=RectM(-0.1, -0.1, 1.0, 1.0),
        net_rect=RectM(0.0, 0.0, 0.8, 0.8),
        shapes=[],
        mount_features=[],
    )
    p1 = PanelData(
        row=0,
        col=1,
        gross_rect=RectM(0.7, -0.1, 1.0, 1.0),
        net_rect=RectM(0.8, 0.0, 0.8, 0.8),
        shapes=[],
        mount_features=[],
    )
    grid = PanelGrid(rows=1, cols=2, panel_size_gross_m=PanelSize(0.8, 0.8))
    
    offsets, w, h = harness._compute_preview_layout_offsets([p0, p1], grid, spacing_m=0.0, view_mode="Facade")
    assert offsets[(0, 0)] == (0.0, 0.0)
    assert offsets[(0, 1)] == (1.0, 0.0)
    assert w == 2.0

    offsets_sheet, w_sheet, h_sheet = harness._compute_preview_layout_offsets([p0, p1], grid, spacing_m=0.0, view_mode="Sheet")
    assert offsets_sheet[(0, 0)] == (0.0, 0.0)
    assert offsets_sheet[(0, 1)] == (0.8, 0.0)
    assert w_sheet == 1.6


def test_panel_halftone_item_paint():
    from app_ui.app.render.panel_drawer import PanelHalftoneItem
    # construct item with mock shapes using QColor
    shapes = [
        ("hexagon", 10.0, 20.0, 5.0, QtGui.QColor(QtCore.Qt.GlobalColor.black)),
        ("star", 30.0, 40.0, 8.0, QtGui.QColor(QtCore.Qt.GlobalColor.black))
    ]
    item = PanelHalftoneItem(shapes)

    
    # create painter and option
    img = QtGui.QImage(100, 100, QtGui.QImage.Format.Format_ARGB32)
    painter = QtGui.QPainter(img)
    option = QtWidgets.QStyleOptionGraphicsItem()
    option.levelOfDetail = 1.0
    
    # call paint
    try:
        item.paint(painter, option)
    finally:
        painter.end()

