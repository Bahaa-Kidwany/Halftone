from __future__ import annotations

try:
    from .theme import apply_app_theme, apply_industrial_theme
    from .workers import WorkerSignals, CancelToken, TaskWorker
    from .widgets.preview_view import PreviewView
    from .viewer3d_stub import (
        Panel3DCanvas,
        NativeViewerBridge,
        Panel3DOpenGLCanvas,
        Panel3DModeDialog,
        Panel3DDialog,
    )
    from .widgets.ribbon import RibbonWidget
    from .app.window import HalftoneApp
except ModuleNotFoundError as exc:
    if getattr(exc, "name", "") != "PySide6":
        raise

    def _missing_pyside6(*_args, **_kwargs):
        raise ModuleNotFoundError("PySide6 is required to use app_ui runtime widgets.")

    apply_app_theme = _missing_pyside6
    apply_industrial_theme = _missing_pyside6
    WorkerSignals = CancelToken = TaskWorker = PreviewView = None
    Panel3DCanvas = NativeViewerBridge = Panel3DOpenGLCanvas = None
    Panel3DModeDialog = Panel3DDialog = RibbonWidget = HalftoneApp = None

__all__ = [
    "apply_industrial_theme",
    "apply_app_theme",
    "WorkerSignals",
    "CancelToken",
    "TaskWorker",
    "PreviewView",
    "Panel3DCanvas",
    "NativeViewerBridge",
    "Panel3DOpenGLCanvas",
    "Panel3DModeDialog",
    "Panel3DDialog",
    "RibbonWidget",
    "HalftoneApp",
]
