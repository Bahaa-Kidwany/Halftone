from __future__ import annotations

from app_ui.app.contracts import PreviewResult
from preview_performance import estimate_halftone_cells


def _format_pixels(value: int) -> str:
    return f"{int(value):,}"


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
                f"Mode: {result.cfg.mode_resolution}/{result.cfg.mode_effective}/{getattr(app, '_last_preview_render_mode', 'unknown')}"
            )
        except Exception:
            pass

    if hasattr(app, "_set_preview_guard_warning"):
        try:
            app._set_preview_guard_warning(result.preview_warning)
        except Exception:
            pass

    image_info = result.image_info
    if image_info is not None:
        try:
            if hasattr(app, "status_preview_pixels"):
                pixel_text = f"Sampling image: {_format_pixels(image_info.fitted_pixels)} px"
                if image_info.decompression_bomb_threshold_exceeded:
                    pixel_text += (
                        f" full resolution; Pillow warns above "
                        f"{_format_pixels(image_info.pixel_budget)}"
                    )
                app.status_preview_pixels.setText(pixel_text)
                app.status_preview_pixels.setToolTip(
                    "This is the grayscale image used to sample tone. "
                    "The Pillow number is a warning threshold, not a resize cap. "
                    "SVG/DXF output is vector geometry and uses the Cell size shown in the editor."
                )
        except Exception:
            pass

    try:
        estimated_cells = estimate_halftone_cells(
            result.cfg.facade_w_m,
            result.cfg.facade_h_m,
            result.cfg.cell_size_m,
            result.cfg.grid_mode,
            result.cfg.dpi,
        )
        generated_holes = sum(len(panel.shapes) for panel in result.panels)
        app.log(
            "Preview complexity -> "
            f"cells={estimated_cells:,}, generated_holes={generated_holes:,}, "
            f"cell_size={result.cfg.cell_size_m * 1000.0:.1f} mm"
        )
        app.status_preview_pixels.setText(
            app.status_preview_pixels.text()
            + f" | grid {estimated_cells:,}; holes {generated_holes:,}"
        )
        app.status_preview_pixels.setToolTip(
            app.status_preview_pixels.toolTip()
            + f"\nCurrent preview grid: {estimated_cells:,} cells; "
            f"generated holes: {generated_holes:,}."
        )
    except Exception:
        pass

    try:
        sig = app._pipeline_config_signature(result.cfg)
        app._last_preview_cfg_signature = sig
        app._last_preview_panels = result.panels
        app._last_preview_grid = result.grid
        app._last_preview_cfg = result.cfg
    except Exception:
        # Keep preview working even if cache bookkeeping fails.
        pass


    if result.source == "manual":
        if result.preview_warning:
            app.log(f"WARNING: {result.preview_warning}")
        app.log(
            "Preview render -> "
            f"mode={getattr(app, '_last_preview_render_mode', 'unknown')}, "
            f"elapsed_ms={getattr(app, '_last_preview_render_ms', 0.0):.1f}"
        )
        app.log("Preview updated (pattern).")
        app.status.showMessage("Preview: done")
    else:
        app.status.showMessage("Preview: done (drag)")
