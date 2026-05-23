from __future__ import annotations

from datetime import datetime

from PySide6 import QtCore

from app_ui.app.contracts import ExportRequest
from app_ui.app.services.export_service import (
    build_3d_scene_payload,
    finalize_3d_scene_result,
    run_export_job,
)
from app_ui.viewer3d_runtime.controller import InstallationViewController
from app_ui.workers import CancelToken


class ExportMixin:
    def export_svg_direct(self):
        self.export_format_combo.setCurrentText("SVG")
        self.run_full_pipeline()

    def export_dxf_direct(self):
        self.export_format_combo.setCurrentText("DXF")
        self.run_full_pipeline()

    def open_3d_view(self):
        try:
            self._preview_drag_timer.stop()
            self._preview_drag_pending_cfg = None

            cfg = self._collect_pipeline_config()
            self._offset_x_m = float(cfg.offset_x_m)
            self._offset_y_m = float(cfg.offset_y_m)
            self._last_mounting_spec = cfg.mount_spec

            if not hasattr(self, "_installation_3d_controller"):
                self._installation_3d_controller = InstallationViewController(self)
            controller = self._installation_3d_controller
            dlg = controller.open_loading_dialog("Building 3D scene...")
            dlg.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose, True)
            self._open_3d_dialogs.append(dlg)
            dlg_id = id(dlg)

            def _release_dialog_ref(*_args) -> None:
                self._open_3d_dialogs = [
                    obj for obj in self._open_3d_dialogs if obj is not None and id(obj) != dlg_id
                ]
                if controller.dialog is not None and id(controller.dialog) == dlg_id:
                    controller.dialog = None

            dlg.destroyed.connect(_release_dialog_ref)

            def _job(token: CancelToken):
                return build_3d_scene_payload(self, cfg, token)

            def _done(out) -> None:
                ok, payload = finalize_3d_scene_result(self, out)
                if not ok or payload is None:
                    return
                if controller.dialog is None:
                    return
                try:
                    controller.set_scene_data(payload)
                    controller.dialog.set_loading_state(False, "")
                    self.status.showMessage("3D view: ready")
                    self.log("3D view ready.")
                except Exception as exc:
                    self.log(f"ERROR in 3D scene handoff: {exc}")
                    self.status.showMessage("3D view failed")

            started = self._start_background_task(
                "3D Build",
                "3D: building scene...",
                _job,
                _done,
                show_modal_progress=False,
                task_key="3D Build",
                set_ui_busy=False,
            )
            if not started:
                self.status.showMessage("A task is already running")
                dlg.set_loading_state(True, "3D build queued: wait for current task.")
            else:
                self.status.showMessage("3D: building scene...")
        except Exception as exc:
            self.log(f"ERROR in 3D view: {exc}")
            self.status.showMessage("3D view failed")

    def run_full_pipeline(self):
        try:
            cfg = self._collect_pipeline_config()
            self._offset_x_m = float(cfg.offset_x_m)
            self._offset_y_m = float(cfg.offset_y_m)
            self._last_mounting_spec = cfg.mount_spec

            req = ExportRequest(
                cfg=cfg,
                out_dir=self.output_dir_edit.text().strip() or "./output_halftone",
                export_mode=self.export_mode_combo.currentText(),
                export_format=self.export_format_combo.currentText(),
                timestamp=datetime.now().strftime("%Y%m%d_%H%M%S"),
            )

            def _job(token: CancelToken):
                return run_export_job(self, req, token)

            def _done(out) -> None:
                if out.cancelled:
                    self.log("Export canceled.")
                    self.status.showMessage("Export: canceled")
                    return
                for msg in out.logs:
                    self.log(str(msg))
                self.status.showMessage("Export: done")

            self.log("Building panels + halftone for export...")
            self._start_background_task("Export", "Export: building...", _job, _done)
        except Exception as exc:
            self.log(f"ERROR: {exc}")
            self.status.showMessage("Export: error")
