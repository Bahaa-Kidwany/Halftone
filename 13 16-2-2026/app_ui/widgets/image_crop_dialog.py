from __future__ import annotations

from dataclasses import dataclass
import math
import os
import tempfile
import uuid

from PIL import Image, ImageOps
from PySide6 import QtCore, QtGui, QtWidgets

from image_processing import compose_image_in_footprint, meters_to_pixels, load_image_safely



IMAGE_FILE_FILTER = "Images (*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff)"
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}


class ImageOpenDialog(QtWidgets.QDialog):
    def __init__(self, parent=None, *, initial_dir: str = "", recent_paths: list[str] | None = None):
        super().__init__(parent)
        self.setWindowTitle("Insert image")
        self.resize(520, 260)
        self.selected_path = ""
        self._initial_dir = str(initial_dir or "")
        self._recent_paths = [str(path).strip() for path in (recent_paths or []) if str(path).strip()]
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

        if self._recent_paths:
            recent = QtWidgets.QLabel(
                "Recent: " + " | ".join(os.path.basename(path) for path in self._recent_paths[:3])
            )
            recent.setWordWrap(True)
            recent.setStyleSheet("QLabel { color: #4B5563; }")
            root.addWidget(recent)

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
            self._initial_dir or (os.path.dirname(self._recent_paths[0]) if self._recent_paths else ""),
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


@dataclass(frozen=True, slots=True)
class ImagePlacementState:
    source_path: str
    x_ratio: float
    y_ratio: float
    width_ratio: float
    height_ratio: float
    footprint_width_m: float
    footprint_height_m: float
    allow_stretch_squeeze: bool = False


def render_image_placement(
    source_path: str,
    placement_state: ImagePlacementState,
    *,
    dpi: float,
) -> str:
    output = render_image_placement_image(
        source_path,
        placement_state,
        dpi=dpi,
    )
    return save_rendered_image_placement(output)


def render_image_placement_image(
    source_path: str,
    placement_state: ImagePlacementState,
    *,
    dpi: float,
    source_image: Image.Image | None = None,
) -> Image.Image:
    # Use load_image_safely to prevent decompression bomb warning/error on startup or import.
    image = (
        source_image
        if source_image is not None
        else load_image_safely(source_path)
    )
    
    # Enforce the program-wide maximum pixel budget limit.
    from image_processing import DEFAULT_PREVIEW_MAX_PIXELS
    pixel_budget = DEFAULT_PREVIEW_MAX_PIXELS
    
    footprint_w_px = max(1, meters_to_pixels(placement_state.footprint_width_m, dpi))
    footprint_h_px = max(1, meters_to_pixels(placement_state.footprint_height_m, dpi))
    
    fitted_pixels = footprint_w_px * footprint_h_px
    # If the computed footprint size exceeds the pixel budget, scale it down to keep within limit.
    if fitted_pixels > pixel_budget:
        scale = math.sqrt(pixel_budget / fitted_pixels)
        footprint_w_px = max(1, int(math.floor(footprint_w_px * scale)))
        footprint_h_px = max(1, int(math.floor(footprint_h_px * scale)))
        
    return compose_image_in_footprint(
        image,
        (footprint_w_px, footprint_h_px),
        (
            placement_state.x_ratio * footprint_w_px,
            placement_state.y_ratio * footprint_h_px,
            placement_state.width_ratio * footprint_w_px,
            placement_state.height_ratio * footprint_h_px,
        ),
        normalize_source=source_image is None,
    )


def save_rendered_image_placement(output: Image.Image) -> str:
    crop_dir = os.path.join(tempfile.gettempdir(), "halftone_image_crops")
    os.makedirs(crop_dir, exist_ok=True)
    crop_path = os.path.join(crop_dir, f"crop_{uuid.uuid4().hex}.bmp")
    # This is an internal temp artifact for the halftone pipeline, so we prefer
    # fast write speed over compressed file size.
    output.convert("L").save(crop_path, format="BMP")
    return crop_path


class ImagePlacementItem(QtWidgets.QGraphicsItem):
    def __init__(
        self,
        color_pixmap: QtGui.QPixmap,
        grayscale_pixmap: QtGui.QPixmap,
        footprint_rect: QtCore.QRectF,
        workspace_rect: QtCore.QRectF,
        on_changed=None,
        allow_stretch_squeeze: bool = True,
    ):
        super().__init__()
        self.color_pixmap = color_pixmap
        self.grayscale_pixmap = grayscale_pixmap
        self.footprint_rect = QtCore.QRectF(footprint_rect)
        self.workspace_rect = QtCore.QRectF(workspace_rect)
        self.on_changed = on_changed
        self.allow_stretch_squeeze = bool(allow_stretch_squeeze)
        self._width = 1.0
        self._height = 1.0
        self._handle = max(6.0, min(footprint_rect.width(), footprint_rect.height()) * 0.025)
        self._min_size = max(12.0, min(footprint_rect.width(), footprint_rect.height()) * 0.06)
        self._drag_mode = ""
        self._press_scene_pos = QtCore.QPointF()
        self._press_scene_rect = QtCore.QRectF()
        self.setAcceptHoverEvents(True)
        self.setFlag(QtWidgets.QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setZValue(5)

    def boundingRect(self) -> QtCore.QRectF:
        margin = self._handle * 0.75
        return QtCore.QRectF(
            -margin,
            -margin,
            self._width + margin * 2.0,
            self._height + margin * 2.0,
        )

    def image_rect(self) -> QtCore.QRectF:
        return QtCore.QRectF(0.0, 0.0, self._width, self._height)

    def scene_image_rect(self) -> QtCore.QRectF:
        return QtCore.QRectF(self.pos().x(), self.pos().y(), self._width, self._height)

    def set_scene_rect(self, rect: QtCore.QRectF) -> None:
        rect = rect.normalized()
        width = max(self._min_size, rect.width())
        height = max(self._min_size, rect.height())
        self.prepareGeometryChange()
        self._width = width
        self._height = height
        self.setPos(rect.left(), rect.top())
        self.update()
        if self.on_changed is not None:
            self.on_changed()

    def _handle_points(self) -> list[QtCore.QPointF]:
        rect = self.image_rect()
        return [
            rect.topLeft(),
            QtCore.QPointF(rect.center().x(), rect.top()),
            rect.topRight(),
            QtCore.QPointF(rect.right(), rect.center().y()),
            rect.bottomRight(),
            QtCore.QPointF(rect.center().x(), rect.bottom()),
            rect.bottomLeft(),
            QtCore.QPointF(rect.left(), rect.center().y()),
        ]

    def _hit_mode(self, pos: QtCore.QPointF) -> str:
        rect = self.image_rect()
        if not self.allow_stretch_squeeze:
            return "move" if rect.contains(pos) else ""
        tolerance = self._handle
        left = abs(pos.x() - rect.left()) <= tolerance
        right = abs(pos.x() - rect.right()) <= tolerance
        top = abs(pos.y() - rect.top()) <= tolerance
        bottom = abs(pos.y() - rect.bottom()) <= tolerance
        if top and left:
            return "top_left"
        if top and right:
            return "top_right"
        if bottom and left:
            return "bottom_left"
        if bottom and right:
            return "bottom_right"
        if left and rect.top() <= pos.y() <= rect.bottom():
            return "left"
        if right and rect.top() <= pos.y() <= rect.bottom():
            return "right"
        if top and rect.left() <= pos.x() <= rect.right():
            return "top"
        if bottom and rect.left() <= pos.x() <= rect.right():
            return "bottom"
        if rect.contains(pos):
            return "move"
        return ""

    @staticmethod
    def _cursor_for_mode(mode: str) -> QtCore.Qt.CursorShape:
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

    def _clamp_move(self, rect: QtCore.QRectF) -> QtCore.QRectF:
        visible = self._handle * 2.0
        min_left = self.workspace_rect.left() - rect.width() + visible
        max_left = self.workspace_rect.right() - visible
        min_top = self.workspace_rect.top() - rect.height() + visible
        max_top = self.workspace_rect.bottom() - visible
        rect.moveLeft(max(min_left, min(max_left, rect.left())))
        rect.moveTop(max(min_top, min(max_top, rect.top())))
        return rect

    def _resize_from_drag(self, delta: QtCore.QPointF) -> QtCore.QRectF:
        rect = QtCore.QRectF(self._press_scene_rect)
        mode = self._drag_mode
        if mode in {"left", "right", "top", "bottom"}:
            if mode == "left":
                rect.setLeft(min(rect.right() - self._min_size, rect.left() + delta.x()))
            elif mode == "right":
                rect.setRight(max(rect.left() + self._min_size, rect.right() + delta.x()))
            elif mode == "top":
                rect.setTop(min(rect.bottom() - self._min_size, rect.top() + delta.y()))
            else:
                rect.setBottom(max(rect.top() + self._min_size, rect.bottom() + delta.y()))
            return rect

        anchor_x = rect.right() if "left" in mode else rect.left()
        anchor_y = rect.bottom() if "top" in mode else rect.top()
        dragged_x = rect.left() + delta.x() if "left" in mode else rect.right() + delta.x()
        dragged_y = rect.top() + delta.y() if "top" in mode else rect.bottom() + delta.y()
        width_from_x = abs(anchor_x - dragged_x)
        height_from_y = abs(anchor_y - dragged_y)
        scale_x = width_from_x / max(1e-9, rect.width())
        scale_y = height_from_y / max(1e-9, rect.height())
        scale = scale_x if abs(scale_x - 1.0) >= abs(scale_y - 1.0) else scale_y
        scale = max(scale, self._min_size / rect.width(), self._min_size / rect.height())
        width = rect.width() * scale
        height = rect.height() * scale
        left = anchor_x - width if "left" in mode else anchor_x
        top = anchor_y - height if "top" in mode else anchor_y
        return QtCore.QRectF(left, top, width, height)

    def hoverMoveEvent(self, event: QtWidgets.QGraphicsSceneHoverEvent) -> None:
        self.setCursor(self._cursor_for_mode(self._hit_mode(event.pos())))
        super().hoverMoveEvent(event)

    def mousePressEvent(self, event: QtWidgets.QGraphicsSceneMouseEvent) -> None:
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            self._drag_mode = self._hit_mode(event.pos())
            if self._drag_mode:
                self._press_scene_pos = event.scenePos()
                self._press_scene_rect = self.scene_image_rect()
                self.setCursor(self._cursor_for_mode(self._drag_mode))
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QtWidgets.QGraphicsSceneMouseEvent) -> None:
        if not self._drag_mode:
            super().mouseMoveEvent(event)
            return
        delta = event.scenePos() - self._press_scene_pos
        if self._drag_mode == "move":
            rect = QtCore.QRectF(self._press_scene_rect)
            rect.translate(delta)
            rect = self._clamp_move(rect)
        else:
            rect = self._resize_from_drag(delta)
        self.set_scene_rect(rect)
        event.accept()

    def mouseReleaseEvent(self, event: QtWidgets.QGraphicsSceneMouseEvent) -> None:
        if event.button() == QtCore.Qt.MouseButton.LeftButton and self._drag_mode:
            self._drag_mode = ""
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paint(self, painter: QtGui.QPainter, option, widget=None) -> None:
        target = self.image_rect()
        source = QtCore.QRectF(self.grayscale_pixmap.rect())
        painter.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.drawPixmap(target, self.grayscale_pixmap, source)

        painter.save()
        painter.setClipRect(
            self.mapRectFromScene(self.footprint_rect),
            QtCore.Qt.ClipOperation.IntersectClip,
        )
        painter.drawPixmap(target, self.color_pixmap, QtCore.QRectF(self.color_pixmap.rect()))
        painter.restore()

        pen_width = max(1.0, self._handle * 0.16)
        outline_color = "#1B65D8" if self.allow_stretch_squeeze else "#9AA4B2"
        painter.setPen(QtGui.QPen(QtGui.QColor(outline_color), pen_width))
        painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
        painter.drawRect(target)
        if self.allow_stretch_squeeze:
            painter.setBrush(QtGui.QColor("#FFFFFF"))
            for point in self._handle_points():
                painter.drawRect(
                    QtCore.QRectF(
                        point.x() - self._handle / 2.0,
                        point.y() - self._handle / 2.0,
                        self._handle,
                        self._handle,
                    )
                )


class FootprintFrameItem(QtWidgets.QGraphicsRectItem):
    def __init__(self, rect: QtCore.QRectF, label: str = "Footprint"):
        super().__init__(rect)
        self.setZValue(10)
        self.setBrush(QtCore.Qt.BrushStyle.NoBrush)
        pen = QtGui.QPen(QtGui.QColor("#F2C94C"))
        pen.setStyle(QtCore.Qt.PenStyle.DashLine)
        pen.setWidthF(max(2.0, min(rect.width(), rect.height()) * 0.006))
        self.setPen(pen)

        self._label = QtWidgets.QGraphicsSimpleTextItem(label, self)
        self._label.setBrush(QtGui.QBrush(QtGui.QColor("#F2C94C")))
        font = self._label.font()
        font.setPointSizeF(max(8.0, font.pointSizeF()))
        self._label.setFont(font)
        self._label.setFlag(
            QtWidgets.QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations,
            True,
        )
        self._label.setPos(8.0, 6.0)


def _qimage_from_pil(img: Image.Image) -> QtGui.QImage:
    rgb = img.convert("RGB")
    qimage = QtGui.QImage(
        rgb.tobytes(),
        rgb.width,
        rgb.height,
        rgb.width * 3,
        QtGui.QImage.Format.Format_RGB888,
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
        placement_state: ImagePlacementState | None = None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Step 2: Position and resize image")
        self.resize(760, 560)
        self.image_path = image_path
        self.crop_path = ""
        self.placement_state: ImagePlacementState | None = None
        self._restore_state = placement_state
        self._default_width_m = max(float(default_width_m), 0.001)
        self._default_height_m = max(float(default_height_m), 0.001)
        self._dpi = max(float(dpi), 0.001)
        self.footprint_width_m = self._default_width_m
        self.footprint_height_m = self._default_height_m

        # Enforce the program-wide maximum pixel budget limit.
        from image_processing import DEFAULT_PREVIEW_MAX_PIXELS
        pixel_budget = DEFAULT_PREVIEW_MAX_PIXELS
        
        # Load the image safely (automatically downscaling if the source itself is too large).
        self._image = load_image_safely(image_path, max_pixels=pixel_budget)
        self._image_w, self._image_h = self._image.size
        
        # Compute the target footprint size in pixels.
        self._footprint_w_px = max(1, meters_to_pixels(self._default_width_m, self._dpi))
        self._footprint_h_px = max(1, meters_to_pixels(self._default_height_m, self._dpi))
        
        # If the target footprint size in pixels exceeds the budget, scale it down.
        fitted_pixels = self._footprint_w_px * self._footprint_h_px
        if fitted_pixels > pixel_budget:
            scale = math.sqrt(pixel_budget / fitted_pixels)
            self._footprint_w_px = max(1, int(math.floor(self._footprint_w_px * scale)))
            self._footprint_h_px = max(1, int(math.floor(self._footprint_h_px * scale)))
            
        self.footprint_rect = QtCore.QRectF(
            0.0,
            0.0,
            float(self._footprint_w_px),
            float(self._footprint_h_px),
        )
        self.workspace_rect = self.footprint_rect.adjusted(
            -self.footprint_rect.width() * 2.0,
            -self.footprint_rect.height() * 2.0,
            self.footprint_rect.width() * 2.0,
            self.footprint_rect.height() * 2.0,
        )

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        note = QtWidgets.QLabel(
            "Drag the image to position it. Drag side handles to stretch or squeeze it; "
            "drag corner handles to resize proportionally. Only the area inside the "
            "yellow footprint border will be used."
        )
        note.setWordWrap(True)
        note.setStyleSheet("QLabel { color: #4B5563; }")
        root.addWidget(note)

        self.allow_stretch_squeeze_checkbox = QtWidgets.QCheckBox("Allow stretch and squeeze")
        self.allow_stretch_squeeze_checkbox.setChecked(
            False if placement_state is None else bool(placement_state.allow_stretch_squeeze)
        )
        self.allow_stretch_squeeze_checkbox.toggled.connect(self._apply_stretch_mode)

        self.scene = QtWidgets.QGraphicsScene(self)
        self.view = QtWidgets.QGraphicsView(self.scene)
        self.view.setRenderHints(
            QtGui.QPainter.RenderHint.Antialiasing
            | QtGui.QPainter.RenderHint.SmoothPixmapTransform
        )
        self.view.setDragMode(QtWidgets.QGraphicsView.DragMode.NoDrag)
        self.view.setBackgroundBrush(QtGui.QBrush(QtGui.QColor("#20242A")))
        self.view.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.view.setSceneRect(self.workspace_rect)
        root.addWidget(self.view, 1)

        background = self.scene.addRect(
            self.footprint_rect,
            QtGui.QPen(QtCore.Qt.PenStyle.NoPen),
            QtGui.QBrush(QtGui.QColor("#FFFFFF")),
        )
        background.setZValue(0)

        color_qimage = _qimage_from_pil(self._image)
        grayscale_qimage = _qimage_from_pil(ImageOps.grayscale(self._image))
        self.image_item = ImagePlacementItem(
            QtGui.QPixmap.fromImage(color_qimage),
            QtGui.QPixmap.fromImage(grayscale_qimage),
            self.footprint_rect,
            self.workspace_rect,
            on_changed=self._update_scene_bounds,
            allow_stretch_squeeze=self.allow_stretch_squeeze_checkbox.isChecked(),
        )
        self.scene.addItem(self.image_item)
        self._add_footprint_frame(
            self.scene,
            self.footprint_rect.width(),
            self.footprint_rect.height(),
            center=self.footprint_rect.center(),
            label="Footprint",
        )

        self.reset_button = QtWidgets.QPushButton("Reset Image")
        self.reset_button.clicked.connect(self._reset_image)

        footer = QtWidgets.QHBoxLayout()
        footer.addWidget(self.allow_stretch_squeeze_checkbox)
        footer.addStretch(1)
        root.addLayout(footer)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        buttons.addButton(self.reset_button, QtWidgets.QDialogButtonBox.ButtonRole.ActionRole)
        root.addWidget(buttons)

        self._restore_or_reset_image()

    def showEvent(self, event: QtGui.QShowEvent) -> None:
        super().showEvent(event)
        screen = self.screen()
        if screen is not None:
            available = screen.availableGeometry()
            self.resize(
                min(self.width(), max(1, int(available.width() * 0.9))),
                min(self.height(), max(1, int(available.height() * 0.9))),
            )
        QtCore.QTimer.singleShot(0, self._fit_view)

    def _fit_view(self) -> None:
        margin_x = self.footprint_rect.width() * 0.14
        margin_y = self.footprint_rect.height() * 0.14
        target = self.footprint_rect.adjusted(-margin_x, -margin_y, margin_x, margin_y)
        self.view.fitInView(target, QtCore.Qt.AspectRatioMode.KeepAspectRatio)

    def _default_image_rect(self) -> QtCore.QRectF:
        scale = max(
            self.footprint_rect.width() / max(1.0, float(self._image_w)),
            self.footprint_rect.height() / max(1.0, float(self._image_h)),
        )
        width = float(self._image_w) * scale
        height = float(self._image_h) * scale
        return QtCore.QRectF(
            self.footprint_rect.center().x() - width * 0.5,
            self.footprint_rect.center().y() - height * 0.5,
            width,
            height,
        )

    def _update_scene_bounds(self) -> None:
        if not hasattr(self, "image_item"):
            return
        bounds = self.workspace_rect.united(self.image_item.scene_image_rect())
        handle_margin = max(self.image_item._handle * 2.0, 12.0)
        self.scene.setSceneRect(
            bounds.adjusted(-handle_margin, -handle_margin, handle_margin, handle_margin)
        )

    def _apply_stretch_mode(self, enabled: bool) -> None:
        if not hasattr(self, "image_item"):
            return
        self.image_item.allow_stretch_squeeze = bool(enabled)
        self.image_item.update()
        self._update_scene_bounds()

    def _restore_or_reset_image(self) -> None:
        state = self._restore_state
        if state is None or os.path.abspath(state.source_path) != os.path.abspath(self.image_path):
            self._reset_image()
            return
        self.image_item.set_scene_rect(
            QtCore.QRectF(
                state.x_ratio * self.footprint_rect.width(),
                state.y_ratio * self.footprint_rect.height(),
                state.width_ratio * self.footprint_rect.width(),
                state.height_ratio * self.footprint_rect.height(),
            )
        )
        self.allow_stretch_squeeze_checkbox.setChecked(bool(state.allow_stretch_squeeze))

    def _reset_image(self) -> None:
        self.image_item.set_scene_rect(self._default_image_rect())

    def accept(self) -> None:
        rect = self.image_item.scene_image_rect()
        self.placement_state = ImagePlacementState(
            source_path=self.image_path,
            x_ratio=rect.left() / self.footprint_rect.width(),
            y_ratio=rect.top() / self.footprint_rect.height(),
            width_ratio=rect.width() / self.footprint_rect.width(),
            height_ratio=rect.height() / self.footprint_rect.height(),
            footprint_width_m=self.footprint_width_m,
            footprint_height_m=self.footprint_height_m,
            allow_stretch_squeeze=self.allow_stretch_squeeze_checkbox.isChecked(),
        )
        super().accept()
