from __future__ import annotations

import math

from PySide6 import QtCore, QtGui, QtWidgets


class PreviewView(QtWidgets.QGraphicsView):
    cursorWorldChanged = QtCore.Signal(float, float)
    zoomChanged = QtCore.Signal(float)

    """
    Preview interaction model:
    - Ctrl + wheel = zoom
    - Wheel = vertical scroll
    - Shift + wheel = horizontal scroll
    - Middle drag = pan viewport
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        self._zoom_factor = 1.15
        self._panning = False
        self._pan_start = QtCore.QPoint()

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

    def drawBackground(self, painter: QtGui.QPainter, rect: QtCore.QRectF) -> None:
        super().drawBackground(painter, rect)
        grid_step = 50.0
        painter.save()
        minor_pen = QtGui.QPen(QtGui.QColor("#D5DBE3"))
        minor_pen.setWidth(1)
        painter.setPen(minor_pen)
        left = math.floor(rect.left() / grid_step) * grid_step
        top = math.floor(rect.top() / grid_step) * grid_step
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
        painter.drawLine(QtCore.QPointF(0.0, rect.top()), QtCore.QPointF(0.0, rect.bottom()))
        painter.drawLine(QtCore.QPointF(rect.left(), 0.0), QtCore.QPointF(rect.right(), 0.0))
        painter.restore()

    def wheelEvent(self, event: QtGui.QWheelEvent) -> None:
        modifiers = event.modifiers()
        delta_y = event.angleDelta().y()
        delta_x = event.angleDelta().x()

        if modifiers & QtCore.Qt.KeyboardModifier.ControlModifier:
            scale_factor = self._zoom_factor if delta_y > 0 else 1 / self._zoom_factor
            self.scale(scale_factor, scale_factor)
            self.zoomChanged.emit(float(self.transform().m11()))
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
