from __future__ import annotations

import os
import tempfile
import uuid

from PIL import Image, ImageOps
from PySide6 import QtCore, QtGui, QtWidgets


IMAGE_FILE_FILTER = "Images (*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff)"
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}


class ImageOpenDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Insert image")
        self.resize(520, 260)
        self.selected_path = ""
        self.setAcceptDrops(True)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(16)

        self.drop_label = QtWidgets.QLabel("Drop an image here")
        self.drop_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.drop_label.setMinimumHeight(120)
        self.drop_label.setStyleSheet(
            "QLabel { border: 2px dashed #7A869A; border-radius: 8px; "
            "background: #F6F8FA; color: #344054; font-size: 16px; }"
        )
        root.addWidget(self.drop_label)

        row = QtWidgets.QHBoxLayout()
        row.addStretch(1)
        open_btn = QtWidgets.QPushButton("Open Image...")
        cancel_btn = QtWidgets.QPushButton("Cancel")
        open_btn.clicked.connect(self._open_file)
        cancel_btn.clicked.connect(self.reject)
        row.addWidget(open_btn)
        row.addWidget(cancel_btn)
        root.addLayout(row)

    def _path_from_mime(self, mime_data: QtCore.QMimeData) -> str:
        if mime_data is None or not mime_data.hasUrls():
            return ""
        for url in mime_data.urls():
            if not url.isLocalFile():
                continue
            path = url.toLocalFile()
            _, ext = os.path.splitext(path)
            if ext.lower() in IMAGE_EXTS and os.path.isfile(path):
                return path
        return ""

    def _open_file(self) -> None:
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "Select image",
            "",
            IMAGE_FILE_FILTER,
        )
        if path:
            self.selected_path = path
            self.accept()

    def dragEnterEvent(self, event: QtGui.QDragEnterEvent) -> None:
        if self._path_from_mime(event.mimeData()):
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event: QtGui.QDragMoveEvent) -> None:
        if self._path_from_mime(event.mimeData()):
            event.acceptProposedAction()
            return
        super().dragMoveEvent(event)

    def dropEvent(self, event: QtGui.QDropEvent) -> None:
        path = self._path_from_mime(event.mimeData())
        if path:
            self.selected_path = path
            event.acceptProposedAction()
            self.accept()
            return
        super().dropEvent(event)


class CropRectItem(QtWidgets.QGraphicsRectItem):
    _HANDLE = 8.0
    _MIN_SIZE = 1.0

    def __init__(self, image_rect: QtCore.QRectF, on_changed=None):
        super().__init__()
        self.image_rect = QtCore.QRectF(image_rect)
        self.on_changed = on_changed
        self._drag_mode = ""
        self._press_scene_pos = QtCore.QPointF()
        self._press_scene_rect = QtCore.QRectF()
        self.setAcceptHoverEvents(True)
        self.setFlag(QtWidgets.QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setBrush(QtGui.QColor(56, 132, 255, 45))
        pen = QtGui.QPen(QtGui.QColor("#1B65D8"))
        pen.setWidth(3)
        self.setPen(pen)
        self.setZValue(10)

    def _hit_mode(self, pos: QtCore.QPointF) -> str:
        rect = self.rect()
        left = abs(pos.x() - rect.left()) <= self._HANDLE
        right = abs(pos.x() - rect.right()) <= self._HANDLE
        top = abs(pos.y() - rect.top()) <= self._HANDLE
        bottom = abs(pos.y() - rect.bottom()) <= self._HANDLE
        if top and left:
            return "top_left"
        if top and right:
            return "top_right"
        if bottom and left:
            return "bottom_left"
        if bottom and right:
            return "bottom_right"
        if left:
            return "left"
        if right:
            return "right"
        if top:
            return "top"
        if bottom:
            return "bottom"
        if rect.contains(pos):
            return "move"
        return ""

    def _cursor_for_mode(self, mode: str) -> QtCore.Qt.CursorShape:
        if mode in {"top_left", "bottom_right"}:
            return QtCore.Qt.CursorShape.SizeFDiagCursor
        if mode in {"top_right", "bottom_left"}:
            return QtCore.Qt.CursorShape.SizeBDiagCursor
        if mode in {"left", "right"}:
            return QtCore.Qt.CursorShape.SizeHorCursor
        if mode in {"top", "bottom"}:
            return QtCore.Qt.CursorShape.SizeVerCursor
        if mode == "move":
            return QtCore.Qt.CursorShape.SizeAllCursor
        return QtCore.Qt.CursorShape.ArrowCursor

    def _set_scene_rect(self, scene_rect: QtCore.QRectF) -> None:
        scene_rect = scene_rect.normalized()
        scene_rect = scene_rect.intersected(self.image_rect)
        if scene_rect.width() < self._MIN_SIZE:
            scene_rect.setWidth(self._MIN_SIZE)
        if scene_rect.height() < self._MIN_SIZE:
            scene_rect.setHeight(self._MIN_SIZE)
        if scene_rect.right() > self.image_rect.right():
            scene_rect.moveRight(self.image_rect.right())
        if scene_rect.bottom() > self.image_rect.bottom():
            scene_rect.moveBottom(self.image_rect.bottom())
        if scene_rect.left() < self.image_rect.left():
            scene_rect.moveLeft(self.image_rect.left())
        if scene_rect.top() < self.image_rect.top():
            scene_rect.moveTop(self.image_rect.top())
        self.prepareGeometryChange()
        self.setPos(scene_rect.topLeft())
        self.setRect(0.0, 0.0, scene_rect.width(), scene_rect.height())
        if self.on_changed is not None:
            self.on_changed()

    def hoverMoveEvent(self, event: QtWidgets.QGraphicsSceneHoverEvent) -> None:
        self.setCursor(self._cursor_for_mode(self._hit_mode(event.pos())))
        super().hoverMoveEvent(event)

    def mousePressEvent(self, event: QtWidgets.QGraphicsSceneMouseEvent) -> None:
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            self._drag_mode = self._hit_mode(event.pos())
            self._press_scene_pos = event.scenePos()
            self._press_scene_rect = self.sceneBoundingRect()
            self.setCursor(self._cursor_for_mode(self._drag_mode))
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QtWidgets.QGraphicsSceneMouseEvent) -> None:
        if not self._drag_mode:
            super().mouseMoveEvent(event)
            return

        delta = event.scenePos() - self._press_scene_pos
        rect = QtCore.QRectF(self._press_scene_rect)
        if self._drag_mode == "move":
            rect.translate(delta)
            if rect.left() < self.image_rect.left():
                rect.moveLeft(self.image_rect.left())
            if rect.top() < self.image_rect.top():
                rect.moveTop(self.image_rect.top())
            if rect.right() > self.image_rect.right():
                rect.moveRight(self.image_rect.right())
            if rect.bottom() > self.image_rect.bottom():
                rect.moveBottom(self.image_rect.bottom())
        else:
            if "left" in self._drag_mode:
                rect.setLeft(rect.left() + delta.x())
            if "right" in self._drag_mode:
                rect.setRight(rect.right() + delta.x())
            if "top" in self._drag_mode:
                rect.setTop(rect.top() + delta.y())
            if "bottom" in self._drag_mode:
                rect.setBottom(rect.bottom() + delta.y())

            rect.setLeft(max(rect.left(), self.image_rect.left()))
            rect.setTop(max(rect.top(), self.image_rect.top()))
            rect.setRight(min(rect.right(), self.image_rect.right()))
            rect.setBottom(min(rect.bottom(), self.image_rect.bottom()))
            if rect.width() < self._MIN_SIZE:
                if "left" in self._drag_mode:
                    rect.setLeft(rect.right() - self._MIN_SIZE)
                else:
                    rect.setRight(rect.left() + self._MIN_SIZE)
            if rect.height() < self._MIN_SIZE:
                if "top" in self._drag_mode:
                    rect.setTop(rect.bottom() - self._MIN_SIZE)
                else:
                    rect.setBottom(rect.top() + self._MIN_SIZE)

        self._set_scene_rect(rect)
        event.accept()

    def mouseReleaseEvent(self, event: QtWidgets.QGraphicsSceneMouseEvent) -> None:
        if event.button() == QtCore.Qt.MouseButton.LeftButton and self._drag_mode:
            self._drag_mode = ""
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paint(self, painter: QtGui.QPainter, option, widget=None) -> None:
        super().paint(painter, option, widget)
        rect = self.rect()
        handle = self._HANDLE
        points = [
            rect.topLeft(),
            QtCore.QPointF(rect.center().x(), rect.top()),
            rect.topRight(),
            QtCore.QPointF(rect.right(), rect.center().y()),
            rect.bottomRight(),
            QtCore.QPointF(rect.center().x(), rect.bottom()),
            rect.bottomLeft(),
            QtCore.QPointF(rect.left(), rect.center().y()),
        ]
        painter.save()
        painter.setBrush(QtGui.QColor("#FFFFFF"))
        painter.setPen(QtGui.QPen(QtGui.QColor("#1B65D8"), 1))
        for point in points:
            painter.drawRect(
                QtCore.QRectF(
                    point.x() - handle / 2.0,
                    point.y() - handle / 2.0,
                    handle,
                    handle,
                )
            )
        painter.restore()


class ImageCropDialog(QtWidgets.QDialog):
    def __init__(
        self,
        image_path: str,
        parent=None,
        default_width_m: float = 1.0,
        default_height_m: float = 1.0,
        dpi: float = 30.0,
    ):
        super().__init__(parent)
        self.setWindowTitle("Select image area")
        self.resize(900, 700)
        self.image_path = image_path
        self.crop_path = ""
        self._default_width_m = max(float(default_width_m), 0.001)
        self._default_height_m = max(float(default_height_m), 0.001)
        self._dpi = max(float(dpi), 0.001)
        self.selected_width_m = self._default_width_m
        self.selected_height_m = self._default_height_m

        self._image = ImageOps.exif_transpose(Image.open(image_path)).convert("RGB")
        self._image_w, self._image_h = self._image.size

        root = QtWidgets.QVBoxLayout(self)

        controls = QtWidgets.QHBoxLayout()
        self.width_edit = QtWidgets.QLineEdit(f"{self._default_width_m:.6f}")
        self.height_edit = QtWidgets.QLineEdit(f"{self._default_height_m:.6f}")
        validator = QtGui.QDoubleValidator(bottom=0.001, top=1e9, decimals=6, parent=self)
        validator.setNotation(QtGui.QDoubleValidator.Notation.StandardNotation)
        self.width_edit.setValidator(validator)
        self.height_edit.setValidator(validator)
        controls.addWidget(QtWidgets.QLabel("Width (m):"))
        controls.addWidget(self.width_edit)
        controls.addWidget(QtWidgets.QLabel("Height (m):"))
        controls.addWidget(self.height_edit)
        controls.addStretch(1)
        root.addLayout(controls)

        self.scene = QtWidgets.QGraphicsScene(self)
        self.view = QtWidgets.QGraphicsView(self.scene)
        self.view.setRenderHints(
            QtGui.QPainter.RenderHint.Antialiasing
            | QtGui.QPainter.RenderHint.SmoothPixmapTransform
        )
        self.view.setDragMode(QtWidgets.QGraphicsView.DragMode.NoDrag)
        self.view.setBackgroundBrush(QtGui.QBrush(QtGui.QColor("#20242A")))
        root.addWidget(self.view, 1)

        qimage = QtGui.QImage(
            self._image.tobytes(),
            self._image_w,
            self._image_h,
            self._image_w * 3,
            QtGui.QImage.Format.Format_RGB888,
        ).copy()
        self.pixmap_item = self.scene.addPixmap(QtGui.QPixmap.fromImage(qimage))
        self.image_rect = QtCore.QRectF(0, 0, self._image_w, self._image_h)
        self.crop_item = CropRectItem(self.image_rect, self._sync_fields_from_crop_rect)
        self.scene.addItem(self.crop_item)
        self.scene.setSceneRect(self.image_rect)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self.width_edit.editingFinished.connect(self._update_crop_rect_for_size)
        self.height_edit.editingFinished.connect(self._update_crop_rect_for_size)
        self._update_crop_rect_for_size()

    def showEvent(self, event: QtGui.QShowEvent) -> None:
        super().showEvent(event)
        QtCore.QTimer.singleShot(0, self._fit_view)

    def _fit_view(self) -> None:
        self.view.fitInView(self.scene.sceneRect(), QtCore.Qt.AspectRatioMode.KeepAspectRatio)

    def _dimensions(self) -> tuple[float, float]:
        width = float(self.width_edit.text().strip())
        height = float(self.height_edit.text().strip())
        if width <= 0 or height <= 0:
            raise ValueError("Width and height must be greater than 0.")
        return width, height

    def _crop_rect_dimensions_m(self) -> tuple[float, float]:
        rect = self.crop_item.sceneBoundingRect().intersected(self.image_rect)
        width_m = (rect.width() / self._dpi) * 0.0254
        height_m = (rect.height() / self._dpi) * 0.0254
        return max(width_m, 0.001), max(height_m, 0.001)

    def _sync_fields_from_crop_rect(self) -> None:
        width_m, height_m = self._crop_rect_dimensions_m()
        self.selected_width_m = width_m
        self.selected_height_m = height_m
        width_blocked = self.width_edit.blockSignals(True)
        height_blocked = self.height_edit.blockSignals(True)
        try:
            self.width_edit.setText(f"{width_m:.6f}")
            self.height_edit.setText(f"{height_m:.6f}")
        finally:
            self.width_edit.blockSignals(width_blocked)
            self.height_edit.blockSignals(height_blocked)

    def _update_crop_rect_for_size(self) -> None:
        try:
            width, height = self._dimensions()
        except Exception:
            return
        crop_w = (width / 0.0254) * self._dpi
        crop_h = (height / 0.0254) * self._dpi
        crop_w = min(max(1.0, crop_w), float(self._image_w))
        crop_h = min(max(1.0, crop_h), float(self._image_h))
        old_center = self.crop_item.sceneBoundingRect().center()
        if old_center.isNull():
            old_center = self.image_rect.center()
        rect = QtCore.QRectF(0, 0, crop_w, crop_h)
        x = old_center.x() - crop_w / 2.0
        y = old_center.y() - crop_h / 2.0
        rect.moveTo(
            min(max(x, 0.0), self._image_w - crop_w),
            min(max(y, 0.0), self._image_h - crop_h),
        )
        self.crop_item._set_scene_rect(rect)

    def accept(self) -> None:
        try:
            self.selected_width_m, self.selected_height_m = self._crop_rect_dimensions_m()
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Invalid dimensions", str(exc))
            return

        rect = self.crop_item.sceneBoundingRect().intersected(self.image_rect)
        left = int(round(rect.left()))
        top = int(round(rect.top()))
        right = int(round(rect.right()))
        bottom = int(round(rect.bottom()))
        if right <= left or bottom <= top:
            QtWidgets.QMessageBox.warning(self, "Invalid crop", "Selected area is empty.")
            return

        crop_dir = os.path.join(tempfile.gettempdir(), "halftone_image_crops")
        os.makedirs(crop_dir, exist_ok=True)
        self.crop_path = os.path.join(crop_dir, f"crop_{uuid.uuid4().hex}.png")
        self._image.crop((left, top, right, bottom)).save(self.crop_path)
        super().accept()
