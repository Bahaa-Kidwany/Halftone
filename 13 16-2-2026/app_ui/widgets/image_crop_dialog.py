from __future__ import annotations

import os
import tempfile
import uuid

from PIL import Image, ImageOps
from PySide6 import QtCore, QtGui, QtWidgets


class CropRectItem(QtWidgets.QGraphicsRectItem):
    def __init__(self, image_rect: QtCore.QRectF):
        super().__init__()
        self.image_rect = QtCore.QRectF(image_rect)
        self.setFlags(
            QtWidgets.QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QtWidgets.QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )
        self.setBrush(QtGui.QColor(56, 132, 255, 45))
        pen = QtGui.QPen(QtGui.QColor("#1B65D8"))
        pen.setWidth(3)
        self.setPen(pen)
        self.setZValue(10)

    def itemChange(self, change, value):
        if change == QtWidgets.QGraphicsItem.GraphicsItemChange.ItemPositionChange:
            rect = self.rect()
            pos = QtCore.QPointF(value)
            max_x = self.image_rect.right() - rect.width()
            max_y = self.image_rect.bottom() - rect.height()
            pos.setX(min(max(pos.x(), self.image_rect.left()), max_x))
            pos.setY(min(max(pos.y(), self.image_rect.top()), max_y))
            return pos
        return super().itemChange(change, value)


class ImageCropDialog(QtWidgets.QDialog):
    def __init__(
        self,
        image_path: str,
        parent=None,
        default_width_m: float = 1.0,
        default_height_m: float = 1.0,
    ):
        super().__init__(parent)
        self.setWindowTitle("Select image area")
        self.resize(900, 700)
        self.image_path = image_path
        self.crop_path = ""
        self.selected_width_m = float(default_width_m)
        self.selected_height_m = float(default_height_m)

        self._image = ImageOps.exif_transpose(Image.open(image_path)).convert("RGB")
        self._image_w, self._image_h = self._image.size

        root = QtWidgets.QVBoxLayout(self)

        controls = QtWidgets.QHBoxLayout()
        self.width_edit = QtWidgets.QLineEdit(f"{max(default_width_m, 0.001):.3f}")
        self.height_edit = QtWidgets.QLineEdit(f"{max(default_height_m, 0.001):.3f}")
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
        self.crop_item = CropRectItem(self.image_rect)
        self.scene.addItem(self.crop_item)
        self.scene.setSceneRect(self.image_rect)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self.width_edit.editingFinished.connect(self._update_crop_rect_for_aspect)
        self.height_edit.editingFinished.connect(self._update_crop_rect_for_aspect)
        self._update_crop_rect_for_aspect()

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

    def _update_crop_rect_for_aspect(self) -> None:
        try:
            width, height = self._dimensions()
        except Exception:
            return
        aspect = width / height
        image_aspect = self._image_w / max(1, self._image_h)
        if aspect >= image_aspect:
            crop_w = float(self._image_w)
            crop_h = crop_w / aspect
        else:
            crop_h = float(self._image_h)
            crop_w = crop_h * aspect
        crop_w = min(max(1.0, crop_w), float(self._image_w))
        crop_h = min(max(1.0, crop_h), float(self._image_h))
        old_center = self.crop_item.sceneBoundingRect().center()
        if old_center.isNull():
            old_center = self.image_rect.center()
        self.crop_item.setRect(0, 0, crop_w, crop_h)
        x = old_center.x() - crop_w / 2.0
        y = old_center.y() - crop_h / 2.0
        self.crop_item.setPos(
            min(max(x, 0.0), self._image_w - crop_w),
            min(max(y, 0.0), self._image_h - crop_h),
        )

    def accept(self) -> None:
        try:
            self.selected_width_m, self.selected_height_m = self._dimensions()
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
