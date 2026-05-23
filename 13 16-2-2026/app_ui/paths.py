from __future__ import annotations

from pathlib import Path


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def app_fonts_dir() -> Path:
    return project_root() / "assets" / "fonts"


def app_shaders_dir() -> Path:
    return project_root() / "assets" / "viewer3d" / "shaders"
