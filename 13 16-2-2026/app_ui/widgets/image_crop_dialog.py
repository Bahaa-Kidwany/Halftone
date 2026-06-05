from __future__ import annotations

import os
import tempfile
import uuid

from PIL import Image, ImageOps
from PySide6 import QtCore, QtGui, QtWidgets

from image_processing import load_and_fit_image_to_facade, meters_to_pixels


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


class FootprintDialog(QtWidgets.QDialog):
    def __init__(
        self,
        parent=None,
        default_width_m: float = 1.0,
        default_height_m: float = 1.0,
    ):
        super().__init__(parent)
        self.setWindowTitle("Step 1: Final footprint")
        self.resize(520, 220)
        self.footprint_width_m = max(float(default_width_m), 0.001)
        self.footprint_height_m = max(float(default_height_m), 0.001)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(14)

        note = QtWidgets.QLabel(
            "Enter the final footprint size first. The next windows will use this footprint as the guide."
        )
        note.setWordWrap(True)
        note.setStyleSheet("QLabel { color: #4B5563; }")
        root.addWidget(note)

        form = QtWidgets.QFormLayout()
        self.width_edit = QtWidgets.QLineEdit(f"{self.footprint_width_m:.6f}")
        self.height_edit = QtWidgets.QLineEdit(f"{self.footprint_height_m:.6f}")
        validator = QtGui.QDoubleValidator(bottom=0.001, top=1e9, decimals=6, parent=self)
        validator.setNotation(QtGui.QDoubleValidator.Notation.StandardNotation)
        self.width_edit.setValidator(validator)
        self.height_edit.setValidator(validator)
        form.addRow("Footprint width (m):", self.width_edit)
        form.addRow("Footprint height (m):", self.height_edit)
        root.addLayout(form)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _dimensions(self) -> tuple[float, float]:
        width = float(self.width_edit.text().strip())
        height = float(self.height_edit.text().strip())
        if width <= 0 or height <= 0:
            raise ValueError("Footprint width and height must be greater than 0.")
        return width, height

    def accept(self) -> None:
        try:
            self.footprint_width_m, self.footprint_height_m = self._dimensions()
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Invalid footprint", str(exc))
            return
        super().accept()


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


class FootprintFrameItem(QtWidgets.QGraphicsRectItem):
    def __init__(self, rect: QtCore.QRectF, label: str = "Footprint"):
        super().__init__(rect)
        self.setZValue(-10)
        self.setBrush(QtGui.QColor(255, 255, 255, 18))
        pen = QtGui.QPen(QtGui.QColor("#8CA0B3"))
        pen.setStyle(QtCore.Qt.PenStyle.DashLine)
        pen.setWidthF(1.6)
        self.setPen(pen)

        self._label = QtWidgets.QGraphicsSimpleTextItem(label, self)
        self._label.setBrush(QtGui.QBrush(QtGui.QColor("#A9B4C0")))
        font = self._label.font()
        font.setPointSizeF(max(7.0, font.pointSizeF() - 0.5))
        self._label.setFont(font)
        self._label.setPos(8.0, 4.0)


def _qimage_from_grayscale_pil(img: Image.Image) -> QtGui.QImage:
    gray = img.convert("L")
    qimage = QtGui.QImage(
        gray.tobytes(),
        gray.width,
        gray.height,
        gray.width,
        QtGui.QImage.Format.Format_Grayscale8,
    )
    return qimage.copy()


def _scene_rect_for_items(*rects: QtCore.QRectF, padding: float = 24.0) -> QtCore.QRectF:
    combined = QtCore.QRectF()
    for rect in rects:
        if rect is None or rect.isNull():
            continue
        if combined.isNull():
            combined = QtCore.QRectF(rect)
        else:
            combined = combined.united(rect)
    if combined.isNull():
        combined = QtCore.QRectF(0.0, 0.0, 1.0, 1.0)
    combined.adjust(-padding, -padding, padding, padding)
    return combined


class _FootprintSceneMixin:
    def _add_footprint_frame(
        self,
        scene: QtWidgets.QGraphicsScene,
        footprint_w_px: float,
        footprint_h_px: float,
        *,
        center: QtCore.QPointF,
        label: str = "Footprint",
    ) -> FootprintFrameItem:
        rect = QtCore.QRectF(
            center.x() - footprint_w_px * 0.5,
            center.y() - footprint_h_px * 0.5,
            footprint_w_px,
            footprint_h_px,
        )
        item = FootprintFrameItem(rect, label=label)
        scene.addItem(item)
        return item


class ImageCropDialog(QtWidgets.QDialog, _FootprintSceneMixin):
    def __init__(
        self,
        image_path: str,
        parent=None,
        default_width_m: float = 1.0,
        default_height_m: float = 1.0,
        dpi: float = 30.0,
    ):
        super().__init__(parent)
        self.setWindowTitle("Step 2: Crop image")
        self.resize(900, 700)
        self.image_path = image_path
        self.crop_path = ""
        self._default_width_m = max(float(default_width_m), 0.001)
        self._default_height_m = max(float(default_height_m), 0.001)
        self._dpi = max(float(dpi), 0.001)
        self.footprint_width_m = self._default_width_m
        self.footprint_height_m = self._default_height_m
        self.selected_width_m = self.footprint_width_m
        self.selected_height_m = self.footprint_height_m
        self.crop_width_m = self.footprint_width_m
        self.crop_height_m = self.footprint_height_m

        self._image = ImageOps.exif_transpose(Image.open(image_path)).convert("RGB")
        self._image_w, self._image_h = self._image.size

        root = QtWidgets.QVBoxLayout(self)

        note = QtWidgets.QLabel(
            "Crop is optional. The dashed frame shows the final footprint guide behind the image."
        )
        note.setWordWrap(True)
        note.setStyleSheet("QLabel { color: #4B5563; }")
        root.addWidget(note)

        self.scene = QtWidgets.QGraphicsScene(self)
        self.view = QtWidgets.QGraphicsView(self.scene)
        self.view.setRenderHints(
            QtGui.QPainter.RenderHint.Antialiasing
            | QtGui.QPainter.RenderHint.SmoothPixmapTransform
        )
        self.view.setDragMode(QtWidgets.QGraphicsView.DragMode.NoDrag)
        self.view.setBackgroundBrush(QtGui.QBrush(QtGui.QColor("#20242A")))
        root.addWidget(self.view, 1)

        self.image_rect = QtCore.QRectF(0, 0, self._image_w, self._image_h)
        footprint_w_px = max(1.0, meters_to_pixels(self._default_width_m, self._dpi))
        footprint_h_px = max(1.0, meters_to_pixels(self._default_height_m, self._dpi))
        scene_rect = _scene_rect_for_items(
            self.image_rect,
            QtCore.QRectF(0.0, 0.0, footprint_w_px, footprint_h_px),
        )
        self.scene.setSceneRect(scene_rect)
        self._add_footprint_frame(
            self.scene,
            footprint_w_px,
            footprint_h_px,
            center=self.image_rect.center(),
            label="Footprint",
        )

        qimage = QtGui.QImage(
            self._image.tobytes(),
            self._image_w,
            self._image_h,
            self._image_w * 3,
            QtGui.QImage.Format.Format_RGB888,
        ).copy()
        self.pixmap_item = self.scene.addPixmap(QtGui.QPixmap.fromImage(qimage))
        self.pixmap_item.setZValue(5)
        self.image_rect = QtCore.QRectF(0, 0, self._image_w, self._image_h)
        self.crop_item = CropRectItem(self.image_rect, self._sync_fields_from_crop_rect)
        self.scene.addItem(self.crop_item)
        self.crop_item.setZValue(15)

        self.full_image_button = QtWidgets.QPushButton("Use Full Image")
        self.full_image_button.clicked.connect(self._use_full_image)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        buttons.addButton(self.full_image_button, QtWidgets.QDialogButtonBox.ButtonRole.ActionRole)
        root.addWidget(buttons)

        self._init_crop_rect()
        self._sync_fields_from_crop_rect()

    def _init_crop_rect(self) -> None:
        ratio = max(1e-9, float(self._default_width_m) / float(self._default_height_m))
        crop_w = max(1.0, float(self._image_w) * 0.75)
        crop_h = crop_w / ratio
        if crop_h > float(self._image_h):
            crop_h = max(1.0, float(self._image_h) * 0.75)
            crop_w = crop_h * ratio
        crop_w = min(crop_w, float(self._image_w))
        crop_h = min(crop_h, float(self._image_h))
        x = max(0.0, (float(self._image_w) - crop_w) / 2.0)
        y = max(0.0, (float(self._image_h) - crop_h) / 2.0)
        self.crop_item._set_scene_rect(QtCore.QRectF(x, y, crop_w, crop_h))

    def showEvent(self, event: QtGui.QShowEvent) -> None:
        super().showEvent(event)
        QtCore.QTimer.singleShot(0, self._fit_view)

    def _fit_view(self) -> None:
        self.view.fitInView(self.scene.sceneRect(), QtCore.Qt.AspectRatioMode.KeepAspectRatio)

    def _sync_fields_from_crop_rect(self) -> None:
        rect = self.crop_item.sceneBoundingRect().intersected(self.image_rect)
        self.crop_width_m = max(0.001, (rect.width() / self._dpi) * 0.0254)
        self.crop_height_m = max(0.001, (rect.height() / self._dpi) * 0.0254)

    def _use_full_image(self) -> None:
        self.crop_item._set_scene_rect(self.image_rect)
        self._sync_fields_from_crop_rect()

    def accept(self) -> None:
        try:
            self._sync_fields_from_crop_rect()
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Invalid crop", str(exc))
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


class ImageFitDialog(QtWidgets.QDialog, _FootprintSceneMixin):
    def __init__(
        self,
        image_path: str,
        parent=None,
        footprint_w_m: float = 1.0,
        footprint_h_m: float = 1.0,
        dpi: float = 30.0,
        fit_mode: str = "Stretch/Squeeze",
    ):
        super().__init__(parent)
        self.setWindowTitle("Step 3: Fit image")
        self.resize(980, 740)
        self.image_path = image_path
        self.footprint_w_m = max(float(footprint_w_m), 0.001)
        self.footprint_h_m = max(float(footprint_h_m), 0.001)
        self._dpi = max(float(dpi), 0.001)
        self.fit_mode = str(fit_mode or "Stretch/Squeeze")

        root = QtWidgets.QVBoxLayout(self)
        note = QtWidgets.QLabel(
            "Choose how the image should fit the footprint. The preview updates live."
        )
        note.setWordWrap(True)
        note.setStyleSheet("QLabel { color: #4B5563; }")
        root.addWidget(note)

        controls = QtWidgets.QHBoxLayout()
        self.fit_mode_combo = QtWidgets.QComboBox()
        self.fit_mode_combo.addItems(["Stretch/Squeeze", "Crop"])
        self.fit_mode_combo.setCurrentText(
            self.fit_mode if self.fit_mode in {"Stretch/Squeeze", "Crop"} else "Stretch/Squeeze"
        )
        controls.addWidget(QtWidgets.QLabel("Fit mode:"))
        controls.addWidget(self.fit_mode_combo)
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

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self.fit_mode_combo.currentTextChanged.connect(self._refresh_preview)
        self._refresh_preview()

    def showEvent(self, event: QtGui.QShowEvent) -> None:
        super().showEvent(event)
        QtCore.QTimer.singleShot(0, self._fit_view)

    def _fit_view(self) -> None:
        self.view.fitInView(self.scene.sceneRect(), QtCore.Qt.AspectRatioMode.KeepAspectRatio)

    def _refresh_preview(self, *_args) -> None:
        self.fit_mode = self.fit_mode_combo.currentText()
        preview = load_and_fit_image_to_facade(
            self.image_path,
            facade_w_m=self.footprint_w_m,
            facade_h_m=self.footprint_h_m,
            dpi=self._dpi,
            fit_mode=self.fit_mode,
        )

        self.scene.clear()
        footprint_w_px = max(1.0, meters_to_pixels(self.footprint_w_m, self._dpi))
        footprint_h_px = max(1.0, meters_to_pixels(self.footprint_h_m, self._dpi))
        footprint_rect = QtCore.QRectF(0.0, 0.0, footprint_w_px, footprint_h_px)
        self.scene.setSceneRect(footprint_rect.adjusted(-24.0, -24.0, 24.0, 24.0))
        self._add_footprint_frame(
            self.scene,
            footprint_w_px,
            footprint_h_px,
            center=footprint_rect.center(),
            label="Footprint",
        )

        qimage = _qimage_from_grayscale_pil(preview)
        self.preview_item = self.scene.addPixmap(QtGui.QPixmap.fromImage(qimage))
        self.preview_item.setZValue(5)

    def accept(self) -> None:
        self.fit_mode = self.fit_mode_combo.currentText()
        super().accept()
