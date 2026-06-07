from __future__ import annotations

try:
    from .window import HalftoneApp
except ModuleNotFoundError as exc:
    if getattr(exc, "name", "") != "PySide6":
        raise
    HalftoneApp = None

__all__ = ["HalftoneApp"]
