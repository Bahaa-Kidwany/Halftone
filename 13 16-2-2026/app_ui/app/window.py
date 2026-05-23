from __future__ import annotations

from PySide6 import QtWidgets

from .mixins_shell import ShellMixin
from .mixins_tabs import TabsMixin
from .mixins_mounting import MountingMixin
from .mixins_pipeline import PipelineMixin
from .mixins_preview_render import PreviewRenderMixin
from .mixins_preview_tasks import PreviewTasksMixin
from .mixins_export import ExportMixin


class HalftoneApp(
    ShellMixin,
    TabsMixin,
    MountingMixin,
    PipelineMixin,
    PreviewRenderMixin,
    PreviewTasksMixin,
    ExportMixin,
    QtWidgets.QMainWindow,
):
    pass
