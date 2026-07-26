from __future__ import annotations

import math

from PySide6 import QtCore, QtGui, QtWidgets


# ──────────────────────────────────────────────────────────────────────────────
# Ruler drawing helpers
# ──────────────────────────────────────────────────────────────────────────────

_RULER_THICKNESS = 22           # px — height of H-ruler / width of V-ruler
_RULER_BG        = QtGui.QColor(30, 30, 38, 210)
_RULER_TICK_MAJ  = QtGui.QColor(200, 205, 215)
_RULER_TICK_MIN  = QtGui.QColor(100, 108, 120)
_RULER_LABEL     = QtGui.QColor(215, 220, 230)
_RULER_CROSSHAIR_X = QtGui.QColor(229, 57, 53, 200)   # #E53935 (Red for X)
_RULER_CROSSHAIR_Y = QtGui.QColor(67, 160, 71, 200)   # #43A047 (Green for Y)
_RULER_CORNER_BG = QtGui.QColor(20, 20, 28, 240)

# Nice human-readable tick intervals (metres). Smallest interval whose
# screen-space length >= _MIN_MINOR_PX is chosen.
_NICE_INTERVALS_M = [
    0.0001, 0.0002, 0.0005,
    0.001,  0.002,  0.005,
    0.01,   0.02,   0.05,
    0.1,    0.2,    0.5,
    1.0,    2.0,    5.0, 10.0, 20.0, 50.0,
]
_MIN_MINOR_PX = 4.0   # minimum pixels between minor ticks


def _pick_interval(px_per_m: float) -> tuple[float, int]:
    """Return (minor_interval_m, major_every_n_minor_ticks)."""
    for interval in _NICE_INTERVALS_M:
        if interval * px_per_m >= _MIN_MINOR_PX:
            major_n = 10 if (interval * 10 * px_per_m) < 300 else 5
            return interval, major_n
    return _NICE_INTERVALS_M[-1], 5


def _fmt_label(value_m: float, interval_m: float) -> str:
    """Format a ruler label in mm / cm / m depending on current scale."""
    if interval_m < 0.01:
        return f"{value_m * 1000:.4g}"          # "50", "125"
    if interval_m < 1.0:
        return f"{value_m * 100:.4g} cm"
    return f"{value_m:.4g} m"


def _draw_ruler_h(
    painter: QtGui.QPainter,
    ruler_rect: QtCore.QRect,
    scene_left_m: float,
    scene_right_m: float,
    px_per_m: float,
    cursor_vx: int | None,
    cursor_mx: float | None,
) -> None:
    """Draw the horizontal (top) ruler strip."""
    painter.fillRect(ruler_rect, _RULER_BG)
    rt = _RULER_THICKNESS
    font = QtGui.QFont("Consolas", 7)
    fm = QtGui.QFontMetrics(font)
    painter.setFont(font)

    minor_m, major_n = _pick_interval(px_per_m)
    major_m = minor_m * major_n
    rl = ruler_rect.left()
    rr = ruler_rect.right()

    start_i = math.floor(scene_left_m  / minor_m)
    end_i   = math.ceil(scene_right_m  / minor_m) + 1

    for i in range(int(start_i), int(end_i)):
        world_m = i * minor_m
        px = int(round((world_m - scene_left_m) * px_per_m + rl))
        if px < rl or px > rr:
            continue
        is_major = (i % major_n == 0)
        if is_major:
            painter.setPen(QtGui.QPen(_RULER_TICK_MAJ, 1.0))
            painter.drawLine(px, rt - 12, px, rt - 1)
            label = _fmt_label(world_m, major_m)
            lw = fm.horizontalAdvance(label)
            if px + 2 + lw < rr and px + 2 > rl:
                painter.setPen(_RULER_LABEL)
                painter.drawText(px + 2, rt - 13, label)
        else:
            painter.setPen(QtGui.QPen(_RULER_TICK_MIN, 1.0))
            painter.drawLine(px, rt - 6, px, rt - 1)

    # Cursor readout
    if cursor_vx is not None and cursor_mx is not None:
        px = cursor_vx
        painter.setPen(QtGui.QPen(_RULER_CROSSHAIR_X, 1.5))
        painter.drawLine(px, 0, px, rt - 1)
        label = f"{cursor_mx * 1000:.1f}"
        lw = fm.horizontalAdvance(label)
        lx = max(rl + 2, min(px - lw // 2, rr - lw - 2))
        painter.fillRect(lx - 1, 1, lw + 2, fm.height(), QtGui.QColor(229, 57, 53, 160))
        painter.setPen(QtCore.Qt.GlobalColor.white)
        painter.drawText(lx, fm.ascent(), label)


def _draw_ruler_v(
    painter: QtGui.QPainter,
    ruler_rect: QtCore.QRect,
    scene_top_m: float,
    scene_bottom_m: float,
    px_per_m: float,
    cursor_vy: int | None,
    cursor_my: float | None,
) -> None:
    """Draw the vertical (left) ruler strip (text rotated -90°)."""
    painter.fillRect(ruler_rect, _RULER_BG)
    rt = _RULER_THICKNESS
    font = QtGui.QFont("Consolas", 7)
    fm = QtGui.QFontMetrics(font)
    painter.setFont(font)

    minor_m, major_n = _pick_interval(px_per_m)
    major_m = minor_m * major_n
    rt_top = ruler_rect.top()
    rb = ruler_rect.bottom()

    start_i = math.floor(scene_top_m    / minor_m)
    end_i   = math.ceil(scene_bottom_m  / minor_m) + 1

    for i in range(int(start_i), int(end_i)):
        world_m = i * minor_m
        py = int(round((world_m - scene_top_m) * px_per_m + rt_top))
        if py < rt_top or py > rb:
            continue
        is_major = (i % major_n == 0)
        if is_major:
            painter.setPen(QtGui.QPen(_RULER_TICK_MAJ, 1.0))
            painter.drawLine(rt - 12, py, rt - 1, py)
            label = _fmt_label(world_m, major_m)
            lw = fm.horizontalAdvance(label)
            if py - 2 > rt_top and py - 2 - lw > rt_top:
                painter.save()
                painter.setPen(_RULER_LABEL)
                painter.translate(rt - 13, py - 2)
                painter.rotate(-90)
                painter.drawText(0, 0, label)
                painter.restore()
        else:
            painter.setPen(QtGui.QPen(_RULER_TICK_MIN, 1.0))
            painter.drawLine(rt - 6, py, rt - 1, py)

    # Cursor readout
    if cursor_vy is not None and cursor_my is not None:
        py = cursor_vy
        painter.setPen(QtGui.QPen(_RULER_CROSSHAIR_Y, 1.5))
        painter.drawLine(0, py, rt - 1, py)
        label = f"{cursor_my * 1000:.1f}"
        lh = fm.height()
        ly = max(rt_top + lh, min(py + lh // 2, rb - 1))
        lw = fm.horizontalAdvance(label)
        painter.save()
        painter.translate(rt - 13, ly)
        painter.rotate(-90)
        painter.fillRect(-1, -lh, lw + 2, lh, QtGui.QColor(67, 160, 71, 160))
        painter.setPen(QtCore.Qt.GlobalColor.white)
        painter.drawText(0, -fm.descent(), label)
        painter.restore()


# ──────────────────────────────────────────────────────────────────────────────
# PreviewView
# ──────────────────────────────────────────────────────────────────────────────

class PreviewView(QtWidgets.QGraphicsView):
    """
    Preview interaction model:
    - Ctrl + wheel = zoom
    - Wheel = vertical scroll
    - Shift + wheel = horizontal scroll
    - Middle drag = pan viewport

    A persistent ruler overlay is drawn in drawForeground using screen-space
    coordinates so that it never scrolls or zooms with the scene content.  The
    ruler reads the current QTransform to derive px-per-metre and automatically
    selects a human-readable tick interval.
    """

    cursorWorldChanged = QtCore.Signal(float, float)
    zoomChanged = QtCore.Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)

        self._zoom_factor = 1.15
        self._panning = False
        self._pan_start = QtCore.QPoint()
        self._cursor_pos: QtCore.QPoint | None = None

        self.setRenderHints(
            QtGui.QPainter.RenderHint.Antialiasing
            | QtGui.QPainter.RenderHint.SmoothPixmapTransform
        )

        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        self.setTransformationAnchor(QtWidgets.QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QtWidgets.QGraphicsView.ViewportAnchor.AnchorViewCenter)

        self.setBackgroundBrush(QtGui.QBrush(QtGui.QColor("#F2F4F7")))
        self.setAcceptDrops(True)

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _preview_scale(self) -> float:
        """Pixels-per-metre ratio used when scene items were built (from PREVIEW_SCALE)."""
        win = self.window()
        return float(getattr(win, "PREVIEW_SCALE", 1500.0))

    def _scene_px_to_m(self, scene_px: float) -> float:
        return scene_px / self._preview_scale()

    # ── Grid background ───────────────────────────────────────────────────────

    def drawBackground(self, painter: QtGui.QPainter, rect: QtCore.QRectF) -> None:
        super().drawBackground(painter, rect)
        grid_step = 50.0
        painter.save()
        minor_pen = QtGui.QPen(QtGui.QColor("#D5DBE3"))
        minor_pen.setWidth(1)
        painter.setPen(minor_pen)
        left = math.floor(rect.left() / grid_step) * grid_step
        top  = math.floor(rect.top()  / grid_step) * grid_step
        x = left
        while x <= rect.right():
            painter.drawLine(QtCore.QPointF(x, rect.top()), QtCore.QPointF(x, rect.bottom()))
            x += grid_step
        y = top
        while y <= rect.bottom():
            painter.drawLine(QtCore.QPointF(rect.left(), y), QtCore.QPointF(rect.right(), y))
            y += grid_step

        axis_pen = QtGui.QPen(QtGui.QColor(62, 140, 200, 120))
        axis_pen.setWidth(2)
        painter.setPen(axis_pen)
        painter.drawLine(QtCore.QPointF(0.0, rect.top()),  QtCore.QPointF(0.0, rect.bottom()))
        painter.drawLine(QtCore.QPointF(rect.left(), 0.0), QtCore.QPointF(rect.right(), 0.0))
        painter.restore()

    # ── Ruler foreground (always in screen / viewport space) ──────────────────

    def drawForeground(self, painter: QtGui.QPainter, _rect: QtCore.QRectF) -> None:
        vp      = self.viewport()
        vp_rect = vp.rect()
        rt      = _RULER_THICKNESS
        ps      = self._preview_scale()

        # Drop the scene transform — paint directly in viewport pixel coords.
        painter.save()
        painter.resetTransform()

        # m11 of the current transform is the viewport-px per scene-px ratio.
        t        = self.transform()
        zoom     = t.m11()
        px_per_m = zoom * ps   # viewport-px per metre

        # Map ruler corner and viewport bottom-right to metres.
        tl_scene = self.mapToScene(QtCore.QPoint(rt, rt))
        br_scene = self.mapToScene(vp_rect.bottomRight())

        scene_left_m   = self._scene_px_to_m(tl_scene.x())
        scene_right_m  = self._scene_px_to_m(br_scene.x())
        scene_top_m    = self._scene_px_to_m(tl_scene.y())
        scene_bottom_m = self._scene_px_to_m(br_scene.y())

        # Cursor
        cursor_vx = cursor_vy = None
        cursor_mx = cursor_my = None
        if self._cursor_pos is not None:
            cp = self._cursor_pos
            cursor_vx = cp.x()
            cursor_vy = cp.y()
            sp = self.mapToScene(cp)
            cursor_mx = self._scene_px_to_m(sp.x())
            cursor_my = self._scene_px_to_m(sp.y())

        # Horizontal ruler — top strip, offset by the corner square width
        h_ruler = QtCore.QRect(rt, 0, vp_rect.width() - rt, rt)
        _draw_ruler_h(
            painter, h_ruler,
            scene_left_m, scene_right_m, px_per_m,
            cursor_vx, cursor_mx,
        )

        # Vertical ruler — left strip, offset below corner square
        v_ruler = QtCore.QRect(0, rt, rt, vp_rect.height() - rt)
        _draw_ruler_v(
            painter, v_ruler,
            scene_top_m, scene_bottom_m, px_per_m,
            cursor_vy, cursor_my,
        )

        # Corner box (covers the rt × rt intersection)
        painter.fillRect(QtCore.QRect(0, 0, rt, rt), _RULER_CORNER_BG)

        # Crosshair lines across the canvas area (outside the ruler strips)
        if cursor_vx is not None:
            ch_pen_x = QtGui.QPen(_RULER_CROSSHAIR_X)
            ch_pen_x.setStyle(QtCore.Qt.PenStyle.DotLine)
            ch_pen_x.setWidthF(1.0)
            painter.setPen(ch_pen_x)
            painter.drawLine(cursor_vx, rt, cursor_vx, vp_rect.height())

            ch_pen_y = QtGui.QPen(_RULER_CROSSHAIR_Y)
            ch_pen_y.setStyle(QtCore.Qt.PenStyle.DotLine)
            ch_pen_y.setWidthF(1.0)
            painter.setPen(ch_pen_y)
            painter.drawLine(rt, cursor_vy, vp_rect.width(), cursor_vy)

        painter.restore()

    # ── Interaction ───────────────────────────────────────────────────────────

    def wheelEvent(self, event: QtGui.QWheelEvent) -> None:
        modifiers = event.modifiers()
        delta_y   = event.angleDelta().y()
        delta_x   = event.angleDelta().x()

        if modifiers & QtCore.Qt.KeyboardModifier.ControlModifier:
            scale_factor = self._zoom_factor if delta_y > 0 else 1 / self._zoom_factor
            self.scale(scale_factor, scale_factor)
            self.zoomChanged.emit(float(self.transform().m11()))
            self.viewport().update()  # repaint ruler at new scale
            event.accept()
            return

        if modifiers & QtCore.Qt.KeyboardModifier.ShiftModifier:
            step = delta_y if delta_y != 0 else delta_x
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - step)
            event.accept()
            return

        if delta_y != 0:
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - delta_y)
            event.accept()
            return

        if delta_x != 0:
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - delta_x)
            event.accept()
            return

        super().wheelEvent(event)

    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:
        if event.button() == QtCore.Qt.MouseButton.MiddleButton:
            self._panning = True
            self.setCursor(QtCore.Qt.CursorShape.ClosedHandCursor)
            self._pan_start = event.pos()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QtGui.QMouseEvent) -> None:
        self._cursor_pos = event.pos()
        self.viewport().update()   # repaint ruler / crosshair
        if self._panning:
            delta = event.pos() - self._pan_start
            self._pan_start = event.pos()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - delta.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - delta.y())
            scene_pos = self.mapToScene(event.pos())
            self.cursorWorldChanged.emit(scene_pos.x(), scene_pos.y())
            event.accept()
            return
        scene_pos = self.mapToScene(event.pos())
        self.cursorWorldChanged.emit(scene_pos.x(), scene_pos.y())
        super().mouseMoveEvent(event)

    def leaveEvent(self, event: QtCore.QEvent) -> None:
        self._cursor_pos = None
        self.viewport().update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event: QtGui.QMouseEvent) -> None:
        if event.button() == QtCore.Qt.MouseButton.MiddleButton and self._panning:
            self._panning = False
            self.setCursor(QtCore.Qt.CursorShape.ArrowCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def dragEnterEvent(self, event: QtGui.QDragEnterEvent) -> None:
        app = self.window()
        if hasattr(app, "can_accept_image_drop") and app.can_accept_image_drop(event.mimeData()):
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event: QtGui.QDragMoveEvent) -> None:
        app = self.window()
        if hasattr(app, "can_accept_image_drop") and app.can_accept_image_drop(event.mimeData()):
            event.acceptProposedAction()
            return
        super().dragMoveEvent(event)

    def dropEvent(self, event: QtGui.QDropEvent) -> None:
        app = self.window()
        if hasattr(app, "handle_image_drop") and app.handle_image_drop(event.mimeData()):
            event.acceptProposedAction()
            return
        super().dropEvent(event)
