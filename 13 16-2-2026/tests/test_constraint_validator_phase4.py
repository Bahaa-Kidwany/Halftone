from __future__ import annotations

from types import SimpleNamespace

import pytest

from app_ui.app.services.constraint_validator import validate_and_apply
from panels import HalftoneShape, PanelData, RectM


def _mk_cfg(**overrides):
    base = dict(
        safety_enabled=True,
        safety_policy="Warn",
        safety_min_web_m=0.002,
        safety_mount_keepout_m=0.001,
        safety_max_open_area_ratio=0.9,
        safety_kerf_m=0.0,
        edge_margin_m=0.0,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _mk_panel(shapes):
    return PanelData(
        row=0,
        col=0,
        gross_rect=RectM(0.0, 0.0, 1.0, 1.0),
        net_rect=RectM(0.0, 0.0, 1.0, 1.0),
        shapes=list(shapes),
        mount_features=[],
    )


def test_warn_policy_reports_min_web_violation():
    a = HalftoneShape(0.5, 0.5, 0.02, "circle")
    b = HalftoneShape(0.509, 0.5, 0.02, "circle")
    panel = _mk_panel([a, b])
    out = validate_and_apply([panel], _mk_cfg(safety_policy="Warn"))
    assert len(out.violations) > 0
    assert out.blocked is False
    assert len(panel.shapes) == 2


def test_auto_remove_policy_removes_unsafe_shapes():
    a = HalftoneShape(0.5, 0.5, 0.02, "circle")
    b = HalftoneShape(0.509, 0.5, 0.02, "circle")
    panel = _mk_panel([a, b])
    out = validate_and_apply([panel], _mk_cfg(safety_policy="Auto-Remove"))
    assert out.removed_count >= 1
    assert len(panel.shapes) <= 1


def test_fail_policy_blocks_output():
    a = HalftoneShape(0.5, 0.5, 0.02, "circle")
    b = HalftoneShape(0.509, 0.5, 0.02, "circle")
    panel = _mk_panel([a, b])
    out = validate_and_apply([panel], _mk_cfg(safety_policy="Fail"))
    assert out.blocked is True
    assert len(out.violations) > 0


def test_validation_honors_cancellation():
    shapes = [
        HalftoneShape(0.01 * index, 0.5, 0.008, "circle")
        for index in range(1000)
    ]
    panel = _mk_panel(shapes)

    with pytest.raises(RuntimeError, match="canceled"):
        validate_and_apply(
            [panel],
            _mk_cfg(safety_policy="Warn"),
            cancelled=lambda: True,
        )
