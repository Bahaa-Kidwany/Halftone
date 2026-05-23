from __future__ import annotations

from PySide6 import QtWidgets

from .viewer3d_runtime.canvas import InstallationCanvas
from .viewer3d_runtime.controller import InstallationViewController
from .viewer3d_runtime.dialog import InstallationViewDialog
from .viewer3d_runtime.native_bridge import NativeViewerBridge

BACKEND_AUTO = "Auto"
BACKEND_NATIVE = "Native OpenGL"
BACKEND_CPU = "CPU"
BACKEND_WEB = "WebGL PBR"


class Panel3DCanvas(InstallationCanvas):
    pass


class Panel3DOpenGLCanvas(InstallationCanvas):
    pass


class Panel3DModeDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("3D Viewer")
        self.setModal(True)
        self.resize(420, 140)
        layout = QtWidgets.QVBoxLayout(self)
        msg = QtWidgets.QLabel("3D backend is selected automatically (Native -> CPU fallback).")
        msg.setWordWrap(True)
        layout.addWidget(msg)
        btn = QtWidgets.QPushButton("OK")
        btn.clicked.connect(self.accept)
        layout.addWidget(btn)

    def selected_mode(self) -> str:
        return BACKEND_AUTO


class Panel3DDialog(InstallationViewDialog):
    pass


class Panel3DDialogStub(InstallationViewDialog):
    pass


__all__ = [
    "BACKEND_AUTO",
    "BACKEND_NATIVE",
    "BACKEND_CPU",
    "BACKEND_WEB",
    "NativeViewerBridge",
    "Panel3DCanvas",
    "Panel3DOpenGLCanvas",
    "Panel3DModeDialog",
    "Panel3DDialog",
    "Panel3DDialogStub",
    "InstallationViewController",
]
