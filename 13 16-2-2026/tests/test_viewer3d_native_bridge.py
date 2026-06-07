from __future__ import annotations

import importlib.util
from pathlib import Path


def _load_native_bridge_module():
    module_path = (
        Path(__file__).resolve().parent.parent
        / "app_ui"
        / "viewer3d_runtime"
        / "native_bridge.py"
    )
    spec = importlib.util.spec_from_file_location("test_native_bridge_module", module_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_native_renderer_disabled_without_opt_in(monkeypatch):
    native_bridge = _load_native_bridge_module()
    monkeypatch.delenv("HALFTONE_ENABLE_NATIVE_3D", raising=False)
    assert native_bridge.native_renderer_enabled_by_default() is False


def test_native_renderer_enabled_with_opt_in(monkeypatch):
    native_bridge = _load_native_bridge_module()
    monkeypatch.setenv("HALFTONE_ENABLE_NATIVE_3D", "1")
    assert native_bridge.native_renderer_enabled_by_default() is True
