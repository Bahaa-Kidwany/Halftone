from __future__ import annotations

import builtins
import importlib.util
import sys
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
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class _FakeNativeViewer:
    def __init__(self, handle: int = 1, stats: dict | None = None, render_stats: dict | None = None) -> None:
        self._handle = handle
        self._stats = stats or {}
        self._render_stats = render_stats or {}

    def create_renderer(self) -> int:
        return self._handle

    def destroy_renderer(self, handle: int) -> None:
        _ = handle

    def get_stats(self, handle: int) -> dict:
        _ = handle
        return dict(self._stats)

    def render_frame(self, handle: int, width: int, height: int, mode_flags: int) -> dict:
        _ = (handle, width, height, mode_flags)
        return dict(self._render_stats)


def test_native_renderer_auto_enabled_without_opt_in():
    native_bridge = _load_native_bridge_module()
    assert native_bridge.native_renderer_enabled_by_default() is False


def test_native_bridge_classifies_missing_module(monkeypatch):
    native_bridge = _load_native_bridge_module()
    original_import = builtins.__import__

    def _fake_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "native_viewer":
            raise ModuleNotFoundError("No module named 'native_viewer'")
        return original_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", _fake_import)
    bridge = native_bridge.NativeViewerBridge(enabled=True)
    assert bridge.available is False
    assert bridge.last_error_reason == "module_missing"
    assert bridge.init_status.reason == "module_missing"


def test_native_bridge_classifies_invalid_handle(monkeypatch):
    native_bridge = _load_native_bridge_module()
    fake = _FakeNativeViewer(handle=0)
    monkeypatch.setitem(sys.modules, "native_viewer", fake)
    bridge = native_bridge.NativeViewerBridge(enabled=True)
    assert bridge.available is False
    assert bridge.last_error_reason == "context_init_failed"


def test_native_bridge_reports_hardware_gpu_stats(monkeypatch):
    native_bridge = _load_native_bridge_module()
    fake = _FakeNativeViewer(
        handle=7,
        stats={
            "ok": True,
            "gpu_vendor": "NVIDIA Corporation",
            "gpu_renderer": "NVIDIA GeForce RTX",
            "gpu_version": "4.6.0 NVIDIA",
            "hardware_accelerated": True,
            "software_renderer_detected": False,
        },
    )
    monkeypatch.setitem(sys.modules, "native_viewer", fake)
    bridge = native_bridge.NativeViewerBridge(enabled=True)
    assert bridge.available is True
    assert bridge.init_status.ok is True
    assert bridge.init_status.gpu_vendor == "NVIDIA Corporation"
    assert bridge.init_status.hardware_accelerated is True


def test_native_bridge_rejects_software_gl_renderer(monkeypatch):
    native_bridge = _load_native_bridge_module()
    fake = _FakeNativeViewer(
        handle=9,
        stats={
            "ok": True,
            "gpu_vendor": "Mesa/X.org",
            "gpu_renderer": "llvmpipe",
            "gpu_version": "4.5 Mesa",
            "hardware_accelerated": False,
            "software_renderer_detected": True,
        },
        render_stats={
            "ok": True,
            "gpu_vendor": "Mesa/X.org",
            "gpu_renderer": "llvmpipe",
            "gpu_version": "4.5 Mesa",
            "hardware_accelerated": False,
            "software_renderer_detected": True,
        },
    )
    monkeypatch.setitem(sys.modules, "native_viewer", fake)
    bridge = native_bridge.NativeViewerBridge(enabled=True)
    result = bridge.render_frame(640, 480, 0)
    assert result["ok"] is False
    assert result["error_reason"] == "software_gl_detected"
    assert "software OpenGL renderer detected" in result["error"]


def test_native_bridge_keeps_legacy_native_module_compatible(monkeypatch):
    native_bridge = _load_native_bridge_module()
    fake = _FakeNativeViewer(
        handle=11,
        stats={"ok": True},
        render_stats={
            "ok": True,
            "backend_effective": "native",
            "fps": 60.0,
            "frame_time_ms": 16.0,
        },
    )
    monkeypatch.setitem(sys.modules, "native_viewer", fake)
    bridge = native_bridge.NativeViewerBridge(enabled=True)
    result = bridge.render_frame(640, 480, 0)
    assert result["ok"] is True
