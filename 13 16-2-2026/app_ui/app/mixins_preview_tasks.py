from __future__ import annotations

from typing import Any, Callable

from PySide6 import QtCore, QtWidgets

from app_ui.app.contracts import PreviewRequest, PreviewResult
from app_ui.app.services.preview_service import apply_preview_result
from app_ui.workers import CancelToken, TaskWorker


class PreviewTasksMixin:
    def _cancel_running_tasks(self) -> None:
        for token in self._running_tasks.values():
            token.cancel()
        self._preview_latest_payload = None
        self._preview_drag_pending_cfg = None
        self._preview_drag_timer.stop()
        self.status.showMessage("Cancelling running task...")
        for key in list(self._active_busy_tasks):
            self._update_busy_task_message(key, "Cancelling...")

    def _start_background_task(
        self,
        name: str,
        busy_message: str,
        fn: Callable[[CancelToken], Any],
        on_result: Callable[[Any], None],
        show_modal_progress: bool = True,
        replace_running_same_task: bool = False,
        task_key: str | None = None,
        set_ui_busy: bool = True,
        on_finished: Callable[[], None] | None = None,
    ) -> bool:
        key = task_key or name
        if self._running_tasks:
            if replace_running_same_task and key in self._running_tasks and len(self._running_tasks) == 1:
                self._running_tasks[key].cancel()
                self.status.showMessage(f"{name}: replacing running request...")
                return False
            self.status.showMessage("A task is already running")
            return False

        token = CancelToken()
        self._running_tasks[key] = token
        self._begin_busy_task(
            key,
            busy_message,
            disable_actions=set_ui_busy,
            cancellable=True,
        )
        if show_modal_progress:
            self._progress_dialog = QtWidgets.QProgressDialog(
                busy_message,
                "Cancel",
                0,
                0,
                self,
            )
            self._progress_dialog.setWindowModality(QtCore.Qt.WindowModality.WindowModal)
            self._progress_dialog.setMinimumDuration(0)
            self._progress_dialog.canceled.connect(self._cancel_running_tasks)
            self._progress_dialog.show()

        worker = TaskWorker(fn, token)

        def _on_error(message: str) -> None:
            self.log(f"ERROR: {message}")
            self.status.showMessage(f"{name}: error")

        def _on_finished() -> None:
            self._running_tasks.pop(key, None)
            self._active_workers.pop(key, None)
            self._end_busy_task(key)
            if self._progress_dialog is not None:
                self._progress_dialog.blockSignals(True)
                self._progress_dialog.close()
                self._progress_dialog = None
            if on_finished is not None:
                on_finished()

        worker.signals.result.connect(on_result)
        worker.signals.error.connect(_on_error)
        worker.signals.finished.connect(_on_finished)
        self._active_workers[key] = worker
        self._thread_pool.start(worker)
        return True

    def request_drag_preview_update(self, flush: bool = False) -> None:
        try:
            cfg = self._collect_pipeline_config()
            self._offset_x_m = float(cfg.offset_x_m)
            self._offset_y_m = float(cfg.offset_y_m)
            self._last_mounting_spec = cfg.mount_spec

            self._preview_drag_pending_cfg = cfg
            if flush:
                self._preview_drag_timer.stop()
                self._flush_drag_preview_request()
            else:
                self._preview_drag_timer.start(self._preview_drag_debounce_ms)
                self.status.showMessage("Preview: updating (drag)...")
        except Exception as exc:
            self.log(f"ERROR in preview: {exc}")
            self.status.showMessage("Preview: error")

    def _flush_drag_preview_request(self) -> None:
        cfg = self._preview_drag_pending_cfg
        self._preview_drag_pending_cfg = None
        if cfg is None:
            return
        self._enqueue_preview_task(cfg, source="drag")

    def _enqueue_preview_task(self, cfg, source: str) -> None:
        # Check if only visual settings changed (which doesn't affect halftone generation)
        last_cfg = getattr(self, "_last_preview_cfg", None)
        last_panels = getattr(self, "_last_preview_panels", None)
        last_grid = getattr(self, "_last_preview_grid", None)
        
        if last_cfg is not None and last_panels is not None and last_grid is not None:
            d1 = cfg.as_dict() if hasattr(cfg, "as_dict") else vars(cfg)
            d2 = last_cfg.as_dict() if hasattr(last_cfg, "as_dict") else vars(last_cfg)
            ignore_keys = {"view_mode", "render_mode", "show_blue_lines"}
            
            only_visual_changed = True
            for k in d1.keys():
                if k in ignore_keys:
                    continue
                if d1[k] != d2.get(k):
                    only_visual_changed = False
                    break
                    
            if only_visual_changed:
                self._last_preview_cfg = cfg
                try:
                    self._render_preview_scene(last_panels, last_grid, cfg)
                    if hasattr(self, "status_mode"):
                        self.status_mode.setText(
                            f"Mode: {cfg.mode_resolution}/{cfg.mode_effective}/vector"
                        )
                    if source == "manual":
                        self.log("Preview updated instantly (visual settings).")
                        self.status.showMessage("Preview: done")
                    else:
                        self.status.showMessage("Preview: done (drag)")
                except Exception as exc:
                    self.log(f"ERROR in instant render: {exc}")
                return

        if any(name != "Preview" for name in self._running_tasks):
            self.status.showMessage("A task is already running")
            return

        self._preview_seq_counter += 1
        seq_id = self._preview_seq_counter
        self._preview_latest_seq_requested = seq_id
        payload = PreviewRequest(cfg=cfg, source=source, seq_id=seq_id)

        if self._preview_running:
            self._preview_latest_payload = payload
            if self._preview_active_token is not None:
                self._preview_active_token.cancel()
            if source == "drag":
                self.status.showMessage("Preview: updating (drag)...")
            else:
                self.status.showMessage("Preview: updating...")
            return

        self._start_preview_task(payload)

    def _start_preview_task(self, payload: PreviewRequest) -> None:
        cfg = payload.cfg
        source = payload.source
        seq_id = payload.seq_id

        if any(name != "Preview" for name in self._running_tasks):
            self.status.showMessage("A task is already running")
            return

        self._preview_running = True
        self._preview_latest_payload = None

        def _job(token: CancelToken) -> PreviewResult:
            if token.cancelled:
                return PreviewResult(cancelled=True, seq_id=seq_id, source=source)
            preview_cfg, preview_warning = self._build_effective_preview_config(cfg)
            try:
                panels, grid, logs, image_info = self._build_panels_with_halftone_from_config(
                    preview_cfg,
                    preview_mode=True,
                    cancelled=lambda: token.cancelled,
                )
            except RuntimeError as exc:
                if "canceled" in str(exc).strip().lower():
                    return PreviewResult(cancelled=True, seq_id=seq_id, source=source)
                raise
            return PreviewResult(
                cancelled=bool(token.cancelled),
                panels=panels,
                grid=grid,
                logs=logs,
                cfg=preview_cfg,
                seq_id=seq_id,
                source=source,
                image_info=image_info,
                preview_warning=preview_warning,
            )

        def _done(out: PreviewResult) -> None:
            if out.seq_id < self._preview_latest_seq_requested:
                return
            apply_preview_result(self, out)

        def _on_finished() -> None:
            self._preview_running = False
            self._preview_active_token = None
            pending = self._preview_latest_payload
            self._preview_latest_payload = None
            if pending is not None and pending.seq_id > seq_id:
                QtCore.QTimer.singleShot(0, lambda p=pending: self._start_preview_task(p))

        if source == "manual":
            self.log("Building panels + halftone for preview...")

        started = self._start_background_task(
            "Preview",
            "Preview: building..." if source == "manual" else "Preview: updating (drag)...",
            _job,
            _done,
            show_modal_progress=(source == "manual"),
            replace_running_same_task=(source == "drag"),
            task_key="Preview",
            set_ui_busy=(source == "manual"),
            on_finished=_on_finished,
        )
        if started:
            self._preview_active_token = self._running_tasks.get("Preview")
            return

        self._preview_running = False
        self._preview_active_token = None

    def update_preview_only(self):
        try:
            self._preview_drag_timer.stop()
            self._preview_drag_pending_cfg = None

            cfg = self._collect_pipeline_config()
            self._offset_x_m = float(cfg.offset_x_m)
            self._offset_y_m = float(cfg.offset_y_m)
            self._last_mounting_spec = cfg.mount_spec
            self._enqueue_preview_task(cfg, source="manual")
        except Exception as exc:
            self.log(f"ERROR in preview: {exc}")
            self.status.showMessage("Preview: error")
