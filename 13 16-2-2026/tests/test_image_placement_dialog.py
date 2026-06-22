from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PIL import Image

pytest.importorskip("PySide6")
from PySide6 import QtCore, QtGui, QtWidgets

from app_ui.widgets.image_crop_dialog import (
    ImageCropDialog,
    ImagePlacementItem,
    ImagePlacementState,
    render_image_placement,
)


def _app() -> QtWidgets.QApplication:
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _placement_item() -> ImagePlacementItem:
    _app()
    image = QtGui.QImage(20, 10, QtGui.QImage.Format.Format_RGB888)
    image.fill(QtGui.QColor("red"))
    pixmap = QtGui.QPixmap.fromImage(image)
    return ImagePlacementItem(
        pixmap,
        pixmap,
        QtCore.QRectF(0, 0, 100, 80),
        QtCore.QRectF(-200, -160, 500, 400),
    )


def test_side_resize_changes_only_one_axis():
    item = _placement_item()
    item.set_scene_rect(QtCore.QRectF(10, 20, 100, 50))
    item._press_scene_rect = item.scene_image_rect()
    item._drag_mode = "right"

    resized = item._resize_from_drag(QtCore.QPointF(30, 40))

    assert resized.width() == 130
    assert resized.height() == 50
    assert resized.top() == 20


def test_corner_resize_preserves_current_displayed_ratio():
    item = _placement_item()
    item.set_scene_rect(QtCore.QRectF(10, 20, 120, 50))
    item._press_scene_rect = item.scene_image_rect()
    item._drag_mode = "bottom_right"

    resized = item._resize_from_drag(QtCore.QPointF(60, 5))

    assert abs((resized.width() / resized.height()) - (120 / 50)) < 1e-9
    assert resized.left() == 10
    assert resized.top() == 20


def test_minimum_size_prevents_inverted_image():
    item = _placement_item()
    item.set_scene_rect(QtCore.QRectF(10, 20, 100, 50))
    item._press_scene_rect = item.scene_image_rect()
    item._drag_mode = "left"

    resized = item._resize_from_drag(QtCore.QPointF(500, 0))

    assert resized.width() >= item._min_size
    assert resized.left() < resized.right()


def test_stretch_handles_can_be_disabled():
    item = _placement_item()
    item.allow_stretch_squeeze = False
    item.set_scene_rect(QtCore.QRectF(10, 20, 100, 50))

    assert item._hit_mode(QtCore.QPointF(-1.0, 40.0)) == ""
    assert item._hit_mode(QtCore.QPointF(30.0, 40.0)) == "move"


def test_dialog_default_covers_footprint_and_restores_ratios(tmp_path):
    _app()
    source_path = tmp_path / "source.png"
    Image.new("RGB", (200, 100), "red").save(source_path)

    dialog = ImageCropDialog(
        str(source_path),
        default_width_m=0.2,
        default_height_m=0.2,
        dpi=10,
    )
    default_rect = dialog.image_item.scene_image_rect()
    assert default_rect.width() >= dialog.footprint_rect.width()
    assert default_rect.height() >= dialog.footprint_rect.height()

    state = ImagePlacementState(
        source_path=str(source_path),
        x_ratio=-0.25,
        y_ratio=0.1,
        width_ratio=1.5,
        height_ratio=0.8,
        footprint_width_m=0.2,
        footprint_height_m=0.2,
    )
    restored = ImageCropDialog(
        str(source_path),
        default_width_m=0.4,
        default_height_m=0.3,
        dpi=10,
        placement_state=state,
    )
    restored_rect = restored.image_item.scene_image_rect()
    assert abs(restored_rect.left() / restored.footprint_rect.width() + 0.25) < 1e-9
    assert abs(restored_rect.top() / restored.footprint_rect.height() - 0.1) < 1e-9
    assert abs(restored_rect.width() / restored.footprint_rect.width() - 1.5) < 1e-9
    assert abs(restored_rect.height() / restored.footprint_rect.height() - 0.8) < 1e-9
    assert restored.allow_stretch_squeeze_checkbox.isChecked() is False


def test_dialog_restores_disabled_stretch_mode(tmp_path):
    _app()
    source_path = tmp_path / "source.png"
    Image.new("RGB", (200, 100), "red").save(source_path)

    state = ImagePlacementState(
        source_path=str(source_path),
        x_ratio=0.0,
        y_ratio=0.0,
        width_ratio=1.0,
        height_ratio=1.0,
        footprint_width_m=0.2,
        footprint_height_m=0.2,
        allow_stretch_squeeze=False,
    )
    dialog = ImageCropDialog(
        str(source_path),
        default_width_m=0.2,
        default_height_m=0.2,
        dpi=10,
        placement_state=state,
    )

    assert dialog.allow_stretch_squeeze_checkbox.isChecked() is False
    assert dialog.image_item.allow_stretch_squeeze is False


def test_render_image_placement_saves_exact_footprint_size_with_white_gap(tmp_path):
    _app()
    source_path = tmp_path / "source.png"
    Image.new("RGB", (20, 20), (10, 100, 200)).save(source_path)
    dialog = ImageCropDialog(
        str(source_path),
        default_width_m=0.1,
        default_height_m=0.1,
        dpi=10,
    )
    dialog.image_item.set_scene_rect(QtCore.QRectF(10, 10, 10, 10))

    dialog.accept()

    assert dialog.result() == QtWidgets.QDialog.DialogCode.Accepted
    crop_path = render_image_placement(
        str(source_path),
        dialog.placement_state,
        dpi=10,
    )
    with Image.open(crop_path) as result:
        assert result.size == (
            int(dialog.footprint_rect.width()),
            int(dialog.footprint_rect.height()),
        )
        assert result.getpixel((0, 0)) == 255
        assert result.getpixel((12, 12)) == 84
