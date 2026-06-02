from __future__ import annotations

from app_ui.app.contracts import PreviewResult


def apply_preview_result(app, result: PreviewResult) -> None:
    if result.cancelled:
        if result.source != "drag":
            app.log("Preview canceled.")
        app.status.showMessage("Preview: canceled")
        return

    if result.panels is None or result.grid is None or result.cfg is None:
        app.log("ERROR: preview result missing required payload.")
        app.status.showMessage("Preview: error")
        return

    if result.source == "manual":
        for msg in result.logs:
            app.log(str(msg))

    try:
        app._render_preview_scene(result.panels, result.grid, result.cfg)
    except Exception as exc:
        app.log(f"ERROR in preview render: {exc}")
        app.status.showMessage("Preview: error")
        return

    if hasattr(app, "status_mode"):
        try:
            app.status_mode.setText(
                f"Mode: {result.cfg.mode_resolution}/{result.cfg.mode_effective}"
            )
        except Exception:
            pass

    try:
        sig = app._pipeline_config_signature(result.cfg)
        app._last_preview_cfg_signature = sig
        app._last_preview_panels = result.panels
        app._last_preview_grid = result.grid
    except Exception:
        # Keep preview working even if cache bookkeeping fails.
        pass

    if result.source == "manual":
        app.log("Preview updated (pattern).")
        app.status.showMessage("Preview: done")
    else:
        app.status.showMessage("Preview: done (drag)")
