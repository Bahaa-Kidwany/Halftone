from __future__ import annotations

from app_ui.app.services.halftone_modes import HalftoneStrategyRegistry
from app_ui.app.services.pipeline_service import collect_pipeline_config


def test_strategy_registry_always_returns_balanced_strategy():
    registry = HalftoneStrategyRegistry()
    balanced = registry.get("Balanced")
    unknown = registry.get("unknown-mode")
    assert balanced.strategy_id == "grid_variable_size"
    assert unknown.strategy_id == "grid_variable_size"


def test_collect_pipeline_config_uses_balanced_defaults(mock_app):
    cfg = collect_pipeline_config(mock_app)
    assert cfg.feature_flags_enabled is False
    assert cfg.feature_flag_mode_system_v1 is False
    assert cfg.mode_selected == "Balanced"
    assert cfg.mode_effective == "Balanced"
    assert cfg.mode_resolution == "default"
