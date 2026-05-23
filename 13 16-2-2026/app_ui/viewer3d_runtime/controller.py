from __future__ import annotations

from typing import Any

from .contracts import InstallationScenePacketV1
from .dialog import InstallationViewDialog


class InstallationViewController:
    def __init__(self, parent=None):
        self.parent = parent
        self.dialog: InstallationViewDialog | None = None

    def open_dialog(self, packet: InstallationScenePacketV1 | None = None) -> InstallationViewDialog:
        if self.dialog is not None:
            try:
                _ = self.dialog.isVisible()
            except RuntimeError:
                self.dialog = None
        if self.dialog is None:
            self.dialog = InstallationViewDialog(self.parent)
        if packet is not None:
            self.dialog.set_scene_packet(packet)
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()
        return self.dialog

    def open_loading_dialog(self, message: str = "Building 3D scene...") -> InstallationViewDialog:
        dlg = self.open_dialog()
        dlg.set_loading_state(True, message)
        return dlg

    def set_scene_data(self, data: dict[str, Any]) -> None:
        if self.dialog is None:
            return
        self.dialog.set_scene_data(data)
