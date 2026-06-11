from __future__ import annotations

import sys
from pathlib import Path


def _warn_native_module_python_mismatch(script_dir: Path) -> None:
    current_tag = f"cp{sys.version_info.major}{sys.version_info.minor}"
    native_files = list(script_dir.glob("native_viewer*.pyd"))
    if not native_files:
        return
    if any(current_tag in native.name.lower() for native in native_files):
        return
    available = ", ".join(sorted(native.name for native in native_files))
    print(
        "Native 3D viewer module does not match the current Python runtime. "
        f"Running {sys.version_info.major}.{sys.version_info.minor}, available modules: {available}. "
        "The app will continue and 3D preview may fall back to CPU."
    )


_warn_native_module_python_mismatch(Path(__file__).resolve().parent)

from PySide6 import QtCore, QtWidgets
from PySide6.QtGui import QSurfaceFormat
from ui import HalftoneApp, apply_app_theme


def _configure_qt_opengl_defaults() -> None:
    QtCore.QCoreApplication.setAttribute(
        QtCore.Qt.ApplicationAttribute.AA_UseDesktopOpenGL,
        True,
    )
    QtCore.QCoreApplication.setAttribute(
        QtCore.Qt.ApplicationAttribute.AA_ShareOpenGLContexts,
        True,
    )
    fmt = QSurfaceFormat()
    fmt.setRenderableType(QSurfaceFormat.RenderableType.OpenGL)
    fmt.setVersion(3, 3)
    fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CompatibilityProfile)
    fmt.setDepthBufferSize(24)
    fmt.setStencilBufferSize(8)
    fmt.setSwapBehavior(QSurfaceFormat.SwapBehavior.DoubleBuffer)
    fmt.setSwapInterval(1)
    fmt.setSamples(8)
    QSurfaceFormat.setDefaultFormat(fmt)


if __name__ == "__main__":
    _configure_qt_opengl_defaults()
    app = QtWidgets.QApplication([])

    settings = QtCore.QSettings("NestingHyperHalftone", "NestingHyperHalftone")
    theme_mode = str(settings.value("ui/theme_mode", "light")).strip().lower()
    if theme_mode not in {"light", "dark"}:
        theme_mode = "light"
    apply_app_theme(app, theme_mode)
    win = HalftoneApp()
    win.show()

    # Non-blocking: starts a background thread and returns immediately.
    # The update dialog (if any) appears after the main window is already visible.
    try:
        from updater import check_for_updates

        check_for_updates(parent=win)
    except Exception as e:
        print(f"Failed to run auto-updater: {e}")

    app.exec()
