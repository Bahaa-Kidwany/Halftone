from __future__ import annotations

import math

from PySide6 import QtWidgets, QtCore, QtGui


class PreviewView(QtWidgets.QGraphicsView):
    cursorWorldChanged = QtCore.Signal(float, float)
    zoomChanged = QtCore.Signal(float)

    """
    QGraphicsView مخصص:
    - Zoom بالماوس ويل
    - Pan بالزر الأوسط
    - Move image (offset) بالزر الأيسر عندما Move image مفعّل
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

        self._dragging_image = False
        self._last_drag_pos = None

        # سلوك أقرب لـ CAD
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
        if event.angleDelta().y() > 0:
            scale_factor = self._zoom_factor
        else:
            scale_factor = 1 / self._zoom_factor
        self.scale(scale_factor, scale_factor)
        self.zoomChanged.emit(float(self.transform().m11()))

    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:
        app = self.window()

        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            if hasattr(app, "move_image_checkbox") and app.move_image_checkbox.isChecked():
                self._dragging_image = True
                self._last_drag_pos = event.pos()
                event.accept()
                return

        if event.button() == QtCore.Qt.MouseButton.MiddleButton:
            self._panning = True
            self.setCursor(QtCore.Qt.CursorShape.ClosedHandCursor)
            self._pan_start = event.pos()
            event.accept()
            return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QtGui.QMouseEvent) -> None:
        app = self.window()

        if self._dragging_image and self._last_drag_pos is not None:
            delta = event.pos() - self._last_drag_pos
            self._last_drag_pos = event.pos()

            # نفس مقياس الرسم المستخدم في update_preview_only
            m_to_px = app.PREVIEW_SCALE
            dx_m = -delta.x() / m_to_px
            dy_m = -delta.y() / m_to_px

            app._offset_x_m += dx_m
            app._offset_y_m += dy_m

            app.offset_x_edit.setText(f"{app._offset_x_m:.3f}")
            app.offset_y_edit.setText(f"{app._offset_y_m:.3f}")

            if hasattr(app, "request_drag_preview_update"):
                app.request_drag_preview_update(flush=False)
            else:
                app.update_preview_only()
            scene_pos = self.mapToScene(event.pos())
            self.cursorWorldChanged.emit(scene_pos.x(), scene_pos.y())
            event.accept()
            return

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
        if event.button() == QtCore.Qt.MouseButton.LeftButton and self._dragging_image:
            app = self.window()
            if hasattr(app, "request_drag_preview_update"):
                app.request_drag_preview_update(flush=True)
            self._dragging_image = False
            self._last_drag_pos = None
            event.accept()
            return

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

