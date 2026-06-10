from __future__ import annotations

import os
import sys
from pathlib import Path


def _candidate_dirs(root: Path) -> list[Path]:
    return [
        root,
        root / "PySide6",
        root / "shiboken6",
    ]


def _apply_qt_dll_search_path() -> None:
    if not getattr(sys, "frozen", False):
        return
    root = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    candidates = [path for path in _candidate_dirs(root) if path.exists()]
    if not candidates:
        return

    existing_path = os.environ.get("PATH", "")
    prefix = os.pathsep.join(str(path) for path in candidates)
    os.environ["PATH"] = prefix + (os.pathsep + existing_path if existing_path else "")

    add_dir = getattr(os, "add_dll_directory", None)
    if add_dir is None:
        return
    for path in candidates:
        try:
            add_dir(str(path))
        except OSError:
            pass


_apply_qt_dll_search_path()
