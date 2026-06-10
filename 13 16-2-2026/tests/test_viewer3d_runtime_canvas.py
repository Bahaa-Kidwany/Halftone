from __future__ import annotations

import pytest

from app_ui.viewer3d_runtime.canvas import InstallationCanvas


def test_idle_supersample_scale_uses_requested_boost_for_medium_viewports():
    scale = InstallationCanvas._compute_idle_supersample_scale(
        1.6,
        width=1280,
        height=720,
        dpr=1.0,
        max_pixels=7_500_000,
    )
    assert scale == pytest.approx(1.6)


def test_idle_supersample_scale_caps_boost_for_large_high_dpi_viewports():
    scale = InstallationCanvas._compute_idle_supersample_scale(
        1.6,
        width=1920,
        height=1080,
        dpr=1.5,
        max_pixels=7_500_000,
    )
    assert 1.0 < scale < 1.6
    assert scale == pytest.approx(1.268, abs=0.01)


def test_idle_supersample_scale_never_drops_below_native_resolution():
    scale = InstallationCanvas._compute_idle_supersample_scale(
        1.6,
        width=3840,
        height=2160,
        dpr=2.0,
        max_pixels=7_500_000,
    )
    assert scale == 1.0
