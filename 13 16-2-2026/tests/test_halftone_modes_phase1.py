from __future__ import annotations

from app_ui.app.services.halftone_modes import (
    HalftoneStrategyRegistry,
    ModeResolver,
)
from app_ui.app.services.pipeline_service import collect_pipeline_config


def test_mode_resolver_legacy_when_flags_disabled(mock_app):
    cfg = collect_pipeline_config(mock_app)
    trace = ModeResolver().resolve(cfg)
    assert trace.effective_mode == "Balanced"
    assert trace.resolution == "legacy"
    assert trace.reason == "feature_flags_disabled"


def test_mode_resolver_uses_selected_when_mode_system_enabled(mock_app):
    mock_app._feature_flags_enabled = True
    mock_app._feature_flag_mode_system_v1 = True
    mock_app._mode_selected = "Smooth Photo"
    cfg = collect_pipeline_config(mock_app)
    trace = ModeResolver().resolve(cfg)
    assert trace.selected_mode == "Smooth Photo"
    assert trace.effective_mode == "Smooth Photo"
    assert trace.resolution == "manual"
    assert trace.reason == "mode_system_enabled"


def test_strategy_registry_falls_back_to_balanced():
    registry = HalftoneStrategyRegistry()
    known = registry.get("Balanced")
    unknown = registry.get("unknown-mode")
    assert known.strategy_id == "grid_variable_size"
    assert unknown.strategy_id == "grid_variable_size"


def test_strategy_registry_contains_smooth_photo():
    registry = HalftoneStrategyRegistry()
    smooth = registry.get("Smooth Photo")
    assert smooth.strategy_id == "smooth_photo_blue_noise"


def test_strategy_registry_contains_exact_tone():
    registry = HalftoneStrategyRegistry()
    exact = registry.get("Exact Tone")
    assert exact.strategy_id == "exact_tone_fixed_hole"


def test_collect_pipeline_config_phase0_1_defaults(mock_app):
    cfg = collect_pipeline_config(mock_app)
    assert cfg.feature_flags_enabled is False
    assert cfg.feature_flag_mode_system_v1 is False
    assert cfg.mode_selected == "Balanced"
    assert cfg.mode_effective == "Balanced"
    assert cfg.mode_resolution == "legacy"


def test_collect_pipeline_config_reads_phase1_app_flags(mock_app):
    mock_app._feature_flags_enabled = True
    mock_app._feature_flag_mode_system_v1 = True
    mock_app._mode_selected = "Exact Tone"
    cfg = collect_pipeline_config(mock_app)
    assert cfg.feature_flags_enabled is True
    assert cfg.feature_flag_mode_system_v1 is True
    assert cfg.mode_selected == "Exact Tone"
    # Effective/resolution remain legacy defaults until resolver runs in pipeline.
    assert cfg.mode_effective == "Balanced"
    assert cfg.mode_resolution == "legacy"


def test_mode_resolver_smooth_photo_when_enabled(mock_app):
    mock_app._feature_flags_enabled = True
    mock_app._feature_flag_mode_system_v1 = True
    mock_app._mode_selected = "Smooth Photo"
    cfg = collect_pipeline_config(mock_app)
    trace = ModeResolver().resolve(cfg)
    assert trace.effective_mode == "Smooth Photo"
    assert trace.resolution == "manual"


def test_mode_resolver_exact_tone_when_enabled(mock_app):
    mock_app._feature_flags_enabled = True
    mock_app._feature_flag_mode_system_v1 = True
    mock_app._mode_selected = "Exact Tone"
    cfg = collect_pipeline_config(mock_app)
    trace = ModeResolver().resolve(cfg)
    assert trace.effective_mode == "Exact Tone"
    assert trace.resolution == "manual"
