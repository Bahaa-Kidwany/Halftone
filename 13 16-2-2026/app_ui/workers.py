from __future__ import annotations

from typing import Any, Callable

from PySide6 import QtCore


class WorkerSignals(QtCore.QObject):
    result = QtCore.Signal(object)
    error = QtCore.Signal(str)
    finished = QtCore.Signal()
    progress = QtCore.Signal(int, str)

class CancelToken:
    def __init__(self) -> None:
        self.cancelled = False

    def cancel(self) -> None:
        self.cancelled = True

class TaskWorker(QtCore.QRunnable):
    def __init__(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        super().__init__()
        self._fn = fn
        self._args = args
        self._kwargs = kwargs
        self.signals = WorkerSignals()
        self.setAutoDelete(True)

    @QtCore.Slot()
    def run(self) -> None:
        try:
            out = self._fn(*self._args, **self._kwargs)
            try:
                self.signals.result.emit(out)
            except RuntimeError:
                # Receiver can be deleted during shutdown/cancel paths.
                return
        except Exception as exc:
            try:
                self.signals.error.emit(str(exc))
            except RuntimeError:
                return
        finally:
            try:
                self.signals.finished.emit()
            except RuntimeError:
                pass

