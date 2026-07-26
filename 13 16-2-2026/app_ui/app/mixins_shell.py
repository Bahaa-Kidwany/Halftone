from __future__ import annotations

import json
import os
from typing import Any

from PySide6 import QtWidgets, QtCore, QtGui

from panels import MountingSpec

from app_ui.theme import apply_app_theme
from app_ui.widgets.preview_view import PreviewView
from app_ui.widgets.ribbon import RibbonWidget
from app_ui.widgets.ui_helpers import DockTitleBar
from app_ui.workers import CancelToken, TaskWorker
from app_ui.app.services.ui_state_service import (
    apply_ui_state,
    bind_ui_state_autosave,
    collect_ui_state,
    load_ui_state,
    save_ui_state,
)


class ShellMixin:
    _IMAGE_DROP_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}
    _DOCK_STATE_VERSION = 2

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Nesting Hyper Halftone")
        self.resize(1300, 850)
        self._settings = QtCore.QSettings("NestingHyperHalftone", "NestingHyperHalftone")
        self._theme_mode = str(self._settings.value("ui/theme_mode", "light")).strip().lower()
        app = QtWidgets.QApplication.instance()
        if app is not None:
            app_theme = str(app.property("app_theme_mode") or "").strip().lower()
            if app_theme in {"light", "dark"}:
                self._theme_mode = app_theme
        if self._theme_mode not in {"light", "dark"}:
            self._theme_mode = "light"

        self.image_path = ""
        self._source_image_path = ""
        self.PREVIEW_SCALE = 1500.0
        self._offset_x_m = 0.0
        self._offset_y_m = 0.0
        self._last_mounting_spec = MountingSpec()
        self.view_mode = "Facade"  # "Facade" أو "Sheet"
        self._thread_pool = QtCore.QThreadPool.globalInstance()
        self._running_tasks: dict[str, CancelToken] = {}
        self._active_workers: dict[str, TaskWorker] = {}
        self._action_controls: list[QtGui.QAction] = []
        self._active_busy_tasks: dict[str, dict[str, Any]] = {}
        self._busy_icon_angle = 0
        self._busy_icon_source: QtGui.QPixmap | None = None
        self._busy_icon_timer = QtCore.QTimer(self)
        self._busy_icon_timer.setInterval(90)
        self._busy_icon_timer.timeout.connect(self._advance_busy_icon)
        self._toolbar_busy_icon: QtWidgets.QLabel | None = None
        self._toolbar_busy_label: QtWidgets.QLabel | None = None
        self._status_busy_icon: QtWidgets.QLabel | None = None
        self._status_busy_label: QtWidgets.QLabel | None = None
        self._progress_dialog: QtWidgets.QProgressDialog | None = None
        self._preview_seq_counter = 0
        self._preview_latest_seq_requested = 0
        self._preview_latest_payload: dict[str, Any] | None = None
        self._preview_active_token: CancelToken | None = None
        self._preview_running = False
        self._preview_drag_debounce_ms = 75
        self._preview_drag_pending_cfg: dict[str, Any] | None = None
        self._preview_drag_timer = QtCore.QTimer(self)
        self._preview_drag_timer.setSingleShot(True)
        self._preview_drag_timer.timeout.connect(self._flush_drag_preview_request)
        self._live_preview_enabled = False
        self._live_preview_debounce_ms = 300
        self._live_preview_timer = QtCore.QTimer(self)
        self._live_preview_timer.setSingleShot(True)
        self._live_preview_timer.timeout.connect(self._trigger_live_preview_update)
        self._last_preview_cfg_signature: str | None = None
        self._last_preview_panels = None
        self._last_preview_grid = None
        self._mounting_focus_request = None
        self._preview_facade_image_cache_key = None
        self._preview_facade_image_cache_image = None
        self._preview_facade_image_cache_info = None
        self._preview_facade_image_cache_sampler = None
        self._prepared_crop_image_cache_path = ""
        self._prepared_crop_image_cache_gray = None
        self._preview_guard_warning = ""
        self._last_3d_full_cfg_signature: str | None = None
        self._last_3d_full_panels = None
        self._last_3d_full_grid = None
        self._open_3d_dialogs: list[QtWidgets.QDialog] = []
        self._auto_halftone_settings = None
        self._ui_state_save_timer = QtCore.QTimer(self)
        self._ui_state_save_timer.setSingleShot(True)
        self._ui_state_save_timer.setInterval(300)
        self._ui_state_save_timer.timeout.connect(self._save_ui_state_now)
        self._ui_state_autosave_connected = False
        self._dock_default_areas: dict[QtWidgets.QDockWidget, QtCore.Qt.DockWidgetArea] = {}
        self._dock_content_widgets: dict[QtWidgets.QDockWidget, QtWidgets.QWidget] = {}
        self._dock_title_bars: dict[QtWidgets.QDockWidget, DockTitleBar] = {}
        self._dock_collapsed: dict[str, bool] = {}
        self._preview_auto_fit_enabled = self._bool_setting(
            self._settings.value("ui/preview_auto_fit", True),
            True,
        )
        self._prompt_for_image_on_startup = self._bool_setting(
            self._settings.value("ui/prompt_for_image_on_startup", True),
            True,
        )
        self._recent_image_paths = self._load_recent_paths("ui/recent_image_paths")
        self._recent_output_dirs = self._load_recent_paths("ui/recent_output_dirs")
        self._last_image_dir = str(self._settings.value("ui/last_image_dir", "") or "").strip()
        self._last_output_dir = str(self._settings.value("ui/last_output_dir", "") or "").strip()

        self._build_window()
        self._build_toolbar()
        self._apply_numeric_validators()
        self._restore_dock_layout_state()
        self._restore_ui_state()
        self._wire_ui_state_autosave()
        self._wire_live_preview_autoupdate()
        self._wire_preview_status_signals()
        self._live_preview_enabled = True

        self._set_app_icon()

        # أول لوج
        self.log("Ready.")
        if self._prompt_for_image_on_startup:
            QtCore.QTimer.singleShot(0, self.prompt_for_startup_image)

    def _set_app_icon(self):
        pixmap = QtGui.QPixmap(64, 64)
        pixmap.fill(QtGui.QColor("#333333"))
        painter = QtGui.QPainter(pixmap)
        painter.setPen(QtGui.QColor("#FFFFFF"))
        font = QtGui.QFont("Arial", 20, QtGui.QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(pixmap.rect(), QtCore.Qt.AlignmentFlag.AlignCenter, "NH")
        painter.end()
        self.setWindowIcon(QtGui.QIcon(pixmap))

    @staticmethod
    def _bool_setting(value: Any, default: bool = False) -> bool:
        if value is None:
            return default
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "on"}
        return bool(value)

    def _load_recent_paths(self, key: str) -> list[str]:
        raw = self._settings.value(key, "[]")
        if isinstance(raw, list):
            return [str(item).strip() for item in raw if str(item).strip()]
        try:
            decoded = json.loads(str(raw))
        except Exception:
            return []
        if not isinstance(decoded, list):
            return []
        return [str(item).strip() for item in decoded if str(item).strip()]

    def _save_recent_paths(self, key: str, values: list[str]) -> None:
        self._settings.setValue(key, json.dumps(values[:8], ensure_ascii=True))

    def _remember_recent_path(self, key: str, values_attr: str, path: str) -> None:
        normalized = str(path or "").strip()
        if not normalized:
            return
        values = list(getattr(self, values_attr, []))
        values = [item for item in values if item != normalized]
        values.insert(0, normalized)
        values = values[:8]
        setattr(self, values_attr, values)
        self._save_recent_paths(key, values)

    def _refresh_image_workflow_actions(self) -> None:
        has_source = bool(str(getattr(self, "_source_image_path", "") or "").strip())
        if not has_source:
            candidate = self.img_path_edit.text().strip() if hasattr(self, "img_path_edit") else ""
            has_source = bool(candidate and os.path.isfile(candidate))
        if hasattr(self, "act_edit_crop"):
            self.act_edit_crop.setEnabled(has_source)
        if hasattr(self, "act_reset_image_placement"):
            self.act_reset_image_placement.setEnabled(has_source)

    def _restore_ui_state(self) -> None:
        try:
            state = load_ui_state(self._settings)
            apply_ui_state(self, state)
            if hasattr(self, "output_dir_edit") and not self.output_dir_edit.text().strip():
                if self._last_output_dir:
                    self.output_dir_edit.setText(self._last_output_dir)
            self._refresh_image_workflow_actions()
        except Exception as exc:
            self.status.showMessage("State restore skipped")
            if hasattr(self, "log_text"):
                self.log(f"WARNING: failed to restore last UI state: {exc}")

    def _request_ui_state_save(self, *_args) -> None:
        if hasattr(self, "_ui_state_save_timer"):
            self._ui_state_save_timer.start(300)

    def _save_ui_state_now(self) -> None:
        try:
            state = collect_ui_state(self)
            save_ui_state(self._settings, state)
            self._save_dock_layout_state()
            self._settings.setValue("ui/preview_auto_fit", self._preview_auto_fit_enabled)
            self._settings.setValue(
                "ui/prompt_for_image_on_startup",
                self._prompt_for_image_on_startup,
            )
        except Exception as exc:
            if hasattr(self, "log_text"):
                self.log(f"WARNING: failed to save UI state: {exc}")

    def _wire_ui_state_autosave(self) -> None:
        if self._ui_state_autosave_connected:
            return
        bind_ui_state_autosave(self, self._request_ui_state_save)
        self._ui_state_autosave_connected = True

    def _wire_live_preview_autoupdate(self) -> None:
        # Widgets that use the fast signal (combos, checkboxes, sliders,
        # and lightweight text edits that don't trigger heavy recalculations).
        preview_widgets_fast = [
            self.facade_w_edit,
            self.facade_h_edit,
            self.dpi_edit,
            self.move_image_checkbox,
            self.panel_mode_combo,
            self.std_panel_combo,
            self.custom_panel_w_edit,
            self.custom_panel_h_edit,
            self.panel_thickness_edit,
            self.cell_size_edit,
            self.min_size_edit,
            self.max_size_edit,
            self.shape_combo,
            self.dark_big_checkbox,
            self.stock_combo,
            self.curve_type_combo,
            self.gamma_edit,
            self.grid_mode_combo,
            self.shape_strategy_combo,
            self.solid_threshold_spinbox,
            self.size_step_combo,
            self.size_step_custom_edit,
            self.solid_threshold_slider,
            self.safety_enable_checkbox,
            self.safety_policy_combo,
            self.sheet_layout_mode_combo,
            self.sheet_allow_rotate_checkbox,
            # Mounting — global enable
            self.mount_enable_checkbox,
            # Mounting — dual-axis feature & placement combos
            self.mount_v_feature_combo,
            self.mount_v_mode_combo,
            self.mount_h_feature_combo,
            self.mount_h_mode_combo,
            # Mounting — shared settings
            self.mount_reference_combo,
            self.mount_side_left,
            self.mount_side_right,
            self.mount_side_top,
            self.mount_side_bottom,
            self.mount_edge_offset_auto_checkbox,
            self.mount_export_mount_checkbox,
            self.mount_export_mark_checkbox,
            self.mount_numbering_checkbox,
            self.mount_numbering_corner_combo,
            # View
            self.view_mode_combo,
            self.render_mode_combo,
            self.export_validation_profile_combo,
            self.show_blue_lines_checkbox,
        ]

        # Heavy numeric QLineEdits use the shared trailing debounce. This lets a
        # newer typed value cancel obsolete work immediately without launching
        # a preview for every keystroke.
        preview_widgets_slow = [
            self.offset_x_edit,
            self.offset_y_edit,
            self.flange_all_edit,
            self.edge_margin_edit,
            self.spacing_edit,
            # Global edge clearance inputs
            self.ec_top_edit,
            self.ec_bottom_edit,
            self.ec_left_edit,
            self.ec_right_edit,
            # Per-axis placement inputs
            self.mount_v_pitch_edit,
            self.mount_v_count_edit,
            self.mount_h_pitch_edit,
            self.mount_h_count_edit,
            # Shared mounting numeric inputs
            self.mount_corner_keepout_edit,
            self.mount_edge_offset_edit,
            self.mount_numbering_text_size_edit,
            self.safety_min_web_edit,
            self.safety_mount_keepout_edit,
            self.safety_max_open_ratio_edit,
            self.safety_kerf_edit,
            self.sheet_width_edit,
            self.sheet_height_edit,
        ]

        for widget in preview_widgets_fast:
            if isinstance(widget, QtWidgets.QLineEdit):
                widget.editingFinished.connect(self._request_live_preview_update)
            elif isinstance(widget, QtWidgets.QComboBox):
                widget.currentIndexChanged.connect(self._request_live_preview_update)
            elif isinstance(widget, QtWidgets.QSlider):
                widget.valueChanged.connect(self._request_live_preview_update)
            elif isinstance(widget, QtWidgets.QDoubleSpinBox):
                widget.valueChanged.connect(self._request_live_preview_update)
            elif isinstance(widget, QtWidgets.QAbstractButton):
                widget.toggled.connect(self._request_live_preview_update)

        for widget in preview_widgets_slow:
            widget.editingFinished.connect(self._request_live_preview_update)

        self._preview_numeric_edits = [
            widget
            for widget in (*preview_widgets_fast, *preview_widgets_slow)
            if isinstance(widget, QtWidgets.QLineEdit)
        ]

        for widget in (self.cell_size_edit, self.min_size_edit, self.max_size_edit):
            widget.editingFinished.connect(self._sync_halftone_size_bounds)

        # Wire dimension widgets inside both per-axis feature page dicts.
        for pages_attr in ("mount_v_feature_pages", "mount_h_feature_pages"):
            for pages in getattr(self, pages_attr, {}).values():
                if not isinstance(pages, dict):
                    continue
                for widget in pages.values():
                    if isinstance(widget, QtWidgets.QLineEdit):
                        self._preview_numeric_edits.append(widget)
                        widget.editingFinished.connect(self._request_live_preview_update)
                    elif isinstance(widget, QtWidgets.QComboBox):
                        widget.currentIndexChanged.connect(self._request_live_preview_update)
                    elif isinstance(widget, QtWidgets.QSlider):
                        widget.valueChanged.connect(self._request_live_preview_update)
                    elif isinstance(widget, QtWidgets.QAbstractButton):
                        widget.toggled.connect(self._request_live_preview_update)


    def _request_live_preview_update(self, *_args) -> None:
        if not getattr(self, "_live_preview_enabled", False):
            return
        if self._preview_running and self._preview_active_token is not None:
            self._preview_active_token.cancel()
            self._update_busy_task_message(
                "Preview",
                "Preview: cancelling outdated settings...",
            )
        if not self._preview_inputs_are_valid():
            self._live_preview_timer.stop()
            self.status.showMessage("Preview: waiting for valid numeric input")
            return
        self._live_preview_timer.start(self._live_preview_debounce_ms)

    def _trigger_live_preview_update(self) -> None:
        if not getattr(self, "_live_preview_enabled", False):
            return
        if not self._preview_inputs_are_valid():
            return
        self.request_drag_preview_update(flush=True)

    def _preview_inputs_are_valid(self) -> bool:
        for edit in getattr(self, "_preview_numeric_edits", []):
            if not edit.isEnabled():
                continue
            if edit.validator() is None:
                continue
            if not edit.text().strip() or not edit.hasAcceptableInput():
                return False
        return True

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:
        try:
            self._save_ui_state_now()
        except Exception:
            pass
        super().closeEvent(event)

    def _configure_dock(
        self,
        dock: QtWidgets.QDockWidget,
        *,
        key: str,
        title: str,
        default_area: QtCore.Qt.DockWidgetArea,
    ) -> None:
        dock.setObjectName(key)
        self._dock_default_areas[dock] = default_area
        self._dock_collapsed.setdefault(key, False)
        content = dock.widget()
        if content is not None:
            self._dock_content_widgets[dock] = content

        title_bar = DockTitleBar(
            title,
            collapse_tip=f"Collapse or expand the {title.lower()} panel",
            redock_tip=f"Return the {title.lower()} panel to its default position",
            show_controls=title.lower() == "log",
            parent=dock,
        )
        title_bar.collapseRequested.connect(lambda d=dock: self.toggle_dock_collapsed(d))
        title_bar.redockRequested.connect(lambda d=dock: self.redock_panel(d))
        dock.setTitleBarWidget(title_bar)
        self._dock_title_bars[dock] = title_bar
        dock.topLevelChanged.connect(self._request_ui_state_save)
        dock.visibilityChanged.connect(self._request_ui_state_save)
        dock.dockLocationChanged.connect(self._request_ui_state_save)

    def _set_dock_collapsed(
        self,
        dock: QtWidgets.QDockWidget,
        collapsed: bool,
        *,
        save_state: bool = True,
    ) -> None:
        key = dock.objectName()
        content = self._dock_content_widgets.get(dock)
        if content is not None:
            content.setVisible(not collapsed)
        title_bar = self._dock_title_bars.get(dock)
        if title_bar is not None:
            title_bar.set_collapsed(collapsed)
        dock.setMinimumHeight(32 if collapsed else 80)
        self._dock_collapsed[key] = bool(collapsed)
        if save_state:
            self._request_ui_state_save()

    def toggle_dock_collapsed(self, dock: QtWidgets.QDockWidget) -> None:
        self._set_dock_collapsed(dock, not self._dock_collapsed.get(dock.objectName(), False))

    def redock_panel(self, dock: QtWidgets.QDockWidget) -> None:
        area = self._dock_default_areas.get(
            dock,
            QtCore.Qt.DockWidgetArea.LeftDockWidgetArea,
        )
        dock.setFloating(False)
        self.addDockWidget(area, dock)
        dock.show()
        self._set_dock_collapsed(dock, False, save_state=False)
        self._request_ui_state_save()

    def _save_dock_layout_state(self) -> None:
        self._settings.setValue("ui/main_window_layout_version", self._DOCK_STATE_VERSION)
        self._settings.setValue("ui/main_window_geometry", self.saveGeometry())
        self._settings.setValue("ui/main_window_state", self.saveState(self._DOCK_STATE_VERSION))
        self._settings.setValue(
            "ui/dock_collapsed",
            json.dumps(self._dock_collapsed, ensure_ascii=True),
        )

    def _restore_dock_layout_state(self) -> None:
        version = int(self._settings.value("ui/main_window_layout_version", 0) or 0)
        if version == self._DOCK_STATE_VERSION:
            geometry = self._settings.value("ui/main_window_geometry", None)
            if isinstance(geometry, QtCore.QByteArray) and not geometry.isEmpty():
                self.restoreGeometry(geometry)
            state = self._settings.value("ui/main_window_state", None)
            if isinstance(state, QtCore.QByteArray) and not state.isEmpty():
                self.restoreState(state, self._DOCK_STATE_VERSION)

        raw_collapsed = self._settings.value("ui/dock_collapsed", "{}")
        try:
            collapsed_map = json.loads(str(raw_collapsed))
        except Exception:
            collapsed_map = {}
        if isinstance(collapsed_map, dict):
            for dock in (self.left_dock, self.right_dock, self.log_dock):
                key = dock.objectName()
                self._set_dock_collapsed(
                    dock,
                    bool(collapsed_map.get(key, False)),
                    save_state=False,
                )

    def log(self, msg: str):
        self.log_text.append(msg)

    def _f(self, edit: QtWidgets.QLineEdit, name: str) -> float:
        try:
            return float(edit.text().strip())
        except Exception:
            raise ValueError(f"Invalid numeric value for: {name}")

    def _build_window(self):
        self.setAcceptDrops(True)

        # Give the right dock full vertical extent so it is never truncated by
        # the bottom Log dock. The bottom dock will span only the space between
        # the left and right docks.
        self.setCorner(
            QtCore.Qt.Corner.BottomRightCorner,
            QtCore.Qt.DockWidgetArea.RightDockWidgetArea,
        )
        self.setCorner(
            QtCore.Qt.Corner.TopRightCorner,
            QtCore.Qt.DockWidgetArea.RightDockWidgetArea,
        )
        # Central = Preview viewport
        central = QtWidgets.QWidget()
        central_layout = QtWidgets.QVBoxLayout(central)
        central_layout.setContentsMargins(6, 6, 6, 6)
        central_layout.setSpacing(6)

        preview_header = QtWidgets.QFrame()
        preview_header.setObjectName("previewHeader")
        preview_header_layout = QtWidgets.QHBoxLayout(preview_header)
        preview_header_layout.setContentsMargins(8, 6, 8, 6)
        preview_header_layout.setSpacing(8)
        preview_title = QtWidgets.QLabel("Preview Workspace")
        preview_title.setObjectName("sectionTitle")
        preview_header_layout.addWidget(preview_title, 0)
        preview_hint = QtWidgets.QLabel(
            "Ctrl+Wheel zoom | Wheel scroll | Shift+Wheel horizontal | Middle drag pan"
        )
        preview_hint.setObjectName("sectionHint")
        preview_hint.setToolTip(
            "Preview controls:\n"
            "Ctrl + wheel = zoom\n"
            "Wheel = vertical scroll\n"
            "Shift + wheel = horizontal scroll\n"
            "Middle mouse drag = pan"
        )
        preview_header_layout.addWidget(preview_hint, 1)
        central_layout.addWidget(preview_header)

        self.preview_view = PreviewView(self)
        self.preview_scene = QtWidgets.QGraphicsScene(self)
        self.preview_view.setScene(self.preview_scene)

        central_layout.addWidget(self.preview_view)
        self.setCentralWidget(central)

        # Left / Right industrial navigation docks
        self.left_dock, self.left_nav_list, self.left_stack = self._create_nav_dock("Primary")
        self.right_dock, self.right_nav_list, self.right_stack = self._create_nav_dock("Secondary")
        self.addDockWidget(QtCore.Qt.DockWidgetArea.LeftDockWidgetArea, self.left_dock)
        self.addDockWidget(QtCore.Qt.DockWidgetArea.RightDockWidgetArea, self.right_dock)
        self._configure_dock(
            self.left_dock,
            key="leftPanelDock",
            title="Workflow",
            default_area=QtCore.Qt.DockWidgetArea.LeftDockWidgetArea,
        )
        self._configure_dock(
            self.right_dock,
            key="rightPanelDock",
            title="Settings",
            default_area=QtCore.Qt.DockWidgetArea.RightDockWidgetArea,
        )

        self._build_tab_image()
        self._build_tab_facade()
        self._build_tab_panels()
        self._build_tab_halftone()
        self._build_tab_mounting()
        self._build_tab_output()
        self._build_tab_preview()
        if self.left_nav_list.count() > 0:
            self.left_nav_list.setCurrentRow(0)
        if self.right_nav_list.count() > 0:
            self.right_nav_list.setCurrentRow(0)

        # Bottom Dock (Log)
        self.log_dock = QtWidgets.QDockWidget("Log", self)
        self.log_dock.setAllowedAreas(
            QtCore.Qt.DockWidgetArea.BottomDockWidgetArea
            | QtCore.Qt.DockWidgetArea.TopDockWidgetArea
        )
        self.log_dock.setFeatures(
            QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetMovable
            | QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetFloatable
        )

        self.log_text = QtWidgets.QTextEdit()
        self.log_text.setObjectName("logOutput")
        self.log_text.setReadOnly(True)
        self.log_text.setMinimumHeight(140)
        self.log_dock.setWidget(self.log_text)

        self.addDockWidget(QtCore.Qt.DockWidgetArea.BottomDockWidgetArea, self.log_dock)
        self._configure_dock(
            self.log_dock,
            key="logDock",
            title="Log",
            default_area=QtCore.Qt.DockWidgetArea.BottomDockWidgetArea,
        )

        # Status bar + live viewport telemetry
        self.status = self.statusBar()
        self.status.showMessage("Idle")
        self.status_coords = QtWidgets.QLabel("X: 0.0 | Y: 0.0")
        self.status_coords.setObjectName("statusMono")
        self.status_zoom = QtWidgets.QLabel("Zoom: 100%")
        self.status_zoom.setObjectName("statusMono")
        self.status_selection = QtWidgets.QLabel("Holes: 0")
        self.status_selection.setObjectName("statusMono")
        self.status_mode = QtWidgets.QLabel("Mode: default/Balanced")
        self.status_mode.setObjectName("statusMono")
        self.status_preview_pixels = QtWidgets.QLabel("Preview px: n/a")
        self.status_preview_pixels.setObjectName("statusMono")
        self.status_preview_warning = QtWidgets.QLabel("")
        self.status_preview_warning.setObjectName("warningLabel")
        self.status_preview_warning.setVisible(False)
        self._status_busy_icon = QtWidgets.QLabel("")
        self._status_busy_icon.setFixedSize(18, 18)
        self._status_busy_icon.setVisible(False)
        self._status_busy_label = QtWidgets.QLabel("")
        self._status_busy_label.setObjectName("warningLabel")
        self._status_busy_label.setVisible(False)
        self.status.addPermanentWidget(self._status_busy_icon)
        self.status.addPermanentWidget(self._status_busy_label)
        self.status.addPermanentWidget(self.status_coords)
        self.status.addPermanentWidget(self.status_zoom)
        self.status.addPermanentWidget(self.status_selection)
        self.status.addPermanentWidget(self.status_mode)
        self.status.addPermanentWidget(self.status_preview_pixels)
        self.status.addPermanentWidget(self.status_preview_warning)

    def _create_nav_dock(self, title: str):
        dock = QtWidgets.QDockWidget(title, self)
        dock.setAllowedAreas(
            QtCore.Qt.DockWidgetArea.LeftDockWidgetArea
            | QtCore.Qt.DockWidgetArea.RightDockWidgetArea
        )
        dock.setFeatures(
            QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetMovable
            | QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetFloatable
        )
        dock.setMinimumWidth(450)

        host = QtWidgets.QWidget()
        host_layout = QtWidgets.QHBoxLayout(host)
        host_layout.setContentsMargins(6, 6, 6, 6)
        host_layout.setSpacing(6)

        nav = QtWidgets.QListWidget()
        nav.setViewMode(QtWidgets.QListView.ViewMode.IconMode)
        nav.setMovement(QtWidgets.QListView.Movement.Static)
        nav.setSpacing(2)
        nav.setIconSize(QtCore.QSize(20, 20))
        nav.setResizeMode(QtWidgets.QListView.ResizeMode.Adjust)
        nav.setFlow(QtWidgets.QListView.Flow.TopToBottom)
        nav.setWrapping(False)
        nav.setMaximumWidth(86)
        nav.setMinimumWidth(86)
        nav.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)

        stack = QtWidgets.QStackedWidget()
        stack.setMinimumWidth(340)
        host_layout.addWidget(nav)
        host_layout.addWidget(stack, 1)
        dock.setWidget(host)
        return dock, nav, stack

    def _nav_icon(self, key: str) -> QtGui.QIcon:
        icon_map = {
            "image": QtWidgets.QStyle.StandardPixmap.SP_DialogOpenButton,
            "facade": QtWidgets.QStyle.StandardPixmap.SP_FileDialogContentsView,
            "panels": QtWidgets.QStyle.StandardPixmap.SP_FileDialogListView,
            "halftone": QtWidgets.QStyle.StandardPixmap.SP_BrowserReload,
            "mounting": QtWidgets.QStyle.StandardPixmap.SP_DriveHDIcon,
            "output": QtWidgets.QStyle.StandardPixmap.SP_DialogSaveButton,
            "preview": QtWidgets.QStyle.StandardPixmap.SP_ComputerIcon,
        }
        pix = icon_map.get(key, QtWidgets.QStyle.StandardPixmap.SP_FileIcon)
        return self.style().standardIcon(pix)

    def _add_settings_page(self, side: str, key: str, title: str, page: QtWidgets.QWidget) -> None:
        if side == "left":
            nav = self.left_nav_list
            stack = self.left_stack
            handler_name = "_left_nav_handler_ready"
        else:
            nav = self.right_nav_list
            stack = self.right_stack
            handler_name = "_right_nav_handler_ready"

        stack.addWidget(page)
        item = QtWidgets.QListWidgetItem(self._nav_icon(key), title)
        item.setToolTip(title)
        item.setData(QtCore.Qt.ItemDataRole.UserRole, stack.count() - 1)
        item.setData(QtCore.Qt.ItemDataRole.UserRole + 1, key)
        nav.addItem(item)
        if nav.count() == 1:
            nav.setCurrentRow(0)
        if not getattr(self, handler_name, False):
            nav.currentItemChanged.connect(
                lambda cur, _prev, s=stack: self._on_settings_nav_changed(cur, s)
            )
            setattr(self, handler_name, True)

    def _on_settings_nav_changed(self, current: QtWidgets.QListWidgetItem | None, stack: QtWidgets.QStackedWidget) -> None:
        if current is None:
            return
        stack.setCurrentIndex(int(current.data(QtCore.Qt.ItemDataRole.UserRole)))
        key = str(current.data(QtCore.Qt.ItemDataRole.UserRole + 1) or "")
        if key == "mounting" and hasattr(self, "_set_mounting_focus_request"):
            self._set_mounting_focus_request("any", None, refresh_preview=True)

    def _begin_busy_task(
        self,
        key: str,
        message: str,
        *,
        disable_actions: bool,
        cancellable: bool = True,
    ) -> None:
        self._active_busy_tasks[str(key)] = {
            "message": str(message or "Working..."),
            "disable_actions": bool(disable_actions),
            "cancellable": bool(cancellable),
        }
        self._refresh_busy_ui()

    def _end_busy_task(self, key: str) -> None:
        self._active_busy_tasks.pop(str(key), None)
        self._refresh_busy_ui()

    def _update_busy_task_message(self, key: str, message: str) -> None:
        task = self._active_busy_tasks.get(str(key))
        if task is not None:
            task["message"] = str(message or "Working...")
            self._refresh_busy_ui()

    def _refresh_busy_ui(self) -> None:
        busy = bool(self._active_busy_tasks)
        latest = next(reversed(self._active_busy_tasks.values()), None) if busy else None
        message = str(latest.get("message", "Working...")) if latest else ""
        disable_actions = any(
            bool(task.get("disable_actions")) for task in self._active_busy_tasks.values()
        )
        cancellable = any(
            bool(task.get("cancellable")) for task in self._active_busy_tasks.values()
        )

        cancel_act = getattr(self, "act_cancel", None)
        for act in self._action_controls:
            if cancel_act is not None and act is cancel_act:
                act.setEnabled(busy and cancellable)
            else:
                act.setEnabled(not disable_actions)
        if self._toolbar_busy_label is not None:
            self._toolbar_busy_label.setText(message if busy else "")
            self._toolbar_busy_label.setVisible(busy)
        if self._toolbar_busy_icon is not None:
            self._toolbar_busy_icon.setVisible(busy)
        if self._status_busy_label is not None:
            self._status_busy_label.setText(message if busy else "")
            self._status_busy_label.setVisible(busy)
        if self._status_busy_icon is not None:
            self._status_busy_icon.setVisible(busy)
        if busy:
            if not self._busy_icon_timer.isActive():
                self._busy_icon_timer.start()
            self._advance_busy_icon()
            self.status.showMessage(message)
        else:
            self._busy_icon_timer.stop()
            self._busy_icon_angle = 0

    def _advance_busy_icon(self) -> None:
        if self._busy_icon_source is None:
            icon = self.style().standardIcon(QtWidgets.QStyle.StandardPixmap.SP_BrowserReload)
            self._busy_icon_source = icon.pixmap(12, 12)
        self._busy_icon_angle = (self._busy_icon_angle + 30) % 360
        transform = QtGui.QTransform().rotate(self._busy_icon_angle)
        pixmap = self._busy_icon_source.transformed(
            transform,
            QtCore.Qt.TransformationMode.SmoothTransformation,
        )
        for label in (self._toolbar_busy_icon, self._status_busy_icon):
            if label is not None:
                label.setPixmap(pixmap)

    def _set_ui_busy(self, busy: bool, message: str = "") -> None:
        if busy:
            self._begin_busy_task(
                "__legacy__",
                message,
                disable_actions=True,
                cancellable=True,
            )
        else:
            self._end_busy_task("__legacy__")

    def _build_toolbar(self):
        self.toolbar = QtWidgets.QToolBar("Main")
        self.toolbar.setObjectName("MainToolbar")
        self.toolbar.setMovable(True)
        self.toolbar.setFloatable(True)
        self.toolbar.setIconSize(QtCore.QSize(18, 18))
        self.toolbar.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.addToolBar(QtCore.Qt.ToolBarArea.TopToolBarArea, self.toolbar)

        def add_action(text: str, slot, icon: QtWidgets.QStyle.StandardPixmap, shortcut: str | None = None):
            action = QtGui.QAction(self.style().standardIcon(icon), text, self)
            if shortcut:
                action.setShortcut(QtGui.QKeySequence(shortcut))
            action.triggered.connect(slot)
            self._action_controls.append(action)
            return action

        self.act_open = add_action(
            "Open Image",
            self.browse_image,
            QtWidgets.QStyle.StandardPixmap.SP_DialogOpenButton,
            "Ctrl+O",
        )
        self.toolbar.addAction(self.act_open)
        self.act_edit_crop = add_action(
            "Edit Crop",
            self.edit_crop,
            QtWidgets.QStyle.StandardPixmap.SP_FileDialogDetailedView,
        )
        self.toolbar.addAction(self.act_edit_crop)
        self.act_preview = add_action(
            "Preview",
            self.update_preview_only,
            QtWidgets.QStyle.StandardPixmap.SP_BrowserReload,
            "F5",
        )
        self.toolbar.addAction(self.act_preview)
        self.act_3d = add_action(
            "3D View",
            self.open_3d_view,
            QtWidgets.QStyle.StandardPixmap.SP_TitleBarMaxButton,
        )
        self.toolbar.addAction(self.act_3d)
        self.toolbar.addSeparator()

        self.act_export = add_action(
            "Export",
            self.run_full_pipeline,
            QtWidgets.QStyle.StandardPixmap.SP_DialogSaveButton,
        )
        self.toolbar.addAction(self.act_export)
        self.act_export_svg = add_action(
            "Export SVG",
            self.export_svg_direct,
            QtWidgets.QStyle.StandardPixmap.SP_DialogSaveButton,
        )
        self.act_export_dxf = add_action(
            "Export DXF",
            self.export_dxf_direct,
            QtWidgets.QStyle.StandardPixmap.SP_DialogSaveButton,
        )
        self.act_fit = add_action(
            "Fit View",
            self.fit_preview,
            QtWidgets.QStyle.StandardPixmap.SP_ArrowUp,
            "F",
        )
        self.toolbar.addAction(self.act_fit)
        self.act_reset_view = add_action(
            "Reset View",
            self.reset_view_transform_only,
            QtWidgets.QStyle.StandardPixmap.SP_ArrowBack,
        )
        self.toolbar.addAction(self.act_reset_view)
        self.act_reset_image_placement = add_action(
            "Reset Placement",
            self.reset_image_placement,
            QtWidgets.QStyle.StandardPixmap.SP_DialogResetButton,
        )
        self.toolbar.addAction(self.act_reset_image_placement)
        self.act_edit_crop.setEnabled(False)
        self.act_reset_image_placement.setEnabled(False)

        self.toolbar.addSeparator()

        self.act_theme = add_action(
            "Theme",
            self.toggle_theme_mode,
            QtWidgets.QStyle.StandardPixmap.SP_FileDialogInfoView,
        )
        self.act_clear_log = add_action(
            "Clear Log",
            lambda: self.log_text.clear(),
            QtWidgets.QStyle.StandardPixmap.SP_DialogDiscardButton,
        )
        self.act_cancel = add_action(
            "Cancel",
            self._cancel_running_tasks,
            QtWidgets.QStyle.StandardPixmap.SP_BrowserStop,
        )
        self.act_cancel.setEnabled(False)

        self.toolbar_more_button = QtWidgets.QToolButton(self.toolbar)
        self.toolbar_more_button.setText("More")
        self.toolbar_more_button.setToolButtonStyle(
            QtCore.Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        self.toolbar_more_button.setIcon(
            self.style().standardIcon(QtWidgets.QStyle.StandardPixmap.SP_TitleBarUnshadeButton)
        )
        self.toolbar_more_button.setPopupMode(
            QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup
        )
        more_menu = QtWidgets.QMenu(self.toolbar_more_button)
        more_menu.addAction(self.act_export_svg)
        more_menu.addAction(self.act_export_dxf)
        more_menu.addSeparator()
        more_menu.addAction(self.act_theme)
        more_menu.addAction(self.act_clear_log)
        more_menu.addAction(self.act_cancel)
        more_menu.addSeparator()
        self.act_toggle_left_panel = self.left_dock.toggleViewAction()
        self.act_toggle_left_panel.setText("Toggle Workflow Panel")
        self.act_toggle_right_panel = self.right_dock.toggleViewAction()
        self.act_toggle_right_panel.setText("Toggle Settings Panel")
        self.act_toggle_log_panel = self.log_dock.toggleViewAction()
        self.act_toggle_log_panel.setText("Toggle Log Panel")
        more_menu.addAction(self.act_toggle_left_panel)
        more_menu.addAction(self.act_toggle_right_panel)
        more_menu.addAction(self.act_toggle_log_panel)
        more_menu.addSeparator()
        self.act_redock_left = QtGui.QAction("Pin Workflow Back", self)
        self.act_redock_left.triggered.connect(lambda: self.redock_panel(self.left_dock))
        self.act_redock_right = QtGui.QAction("Pin Settings Back", self)
        self.act_redock_right.triggered.connect(lambda: self.redock_panel(self.right_dock))
        self.act_redock_log = QtGui.QAction("Pin Log Back", self)
        self.act_redock_log.triggered.connect(lambda: self.redock_panel(self.log_dock))
        more_menu.addAction(self.act_redock_left)
        more_menu.addAction(self.act_redock_right)
        more_menu.addAction(self.act_redock_log)
        more_menu.addSeparator()
        self.act_preview_auto_fit = QtGui.QAction("Auto-fit after preview", self)
        self.act_preview_auto_fit.setCheckable(True)
        self.act_preview_auto_fit.setChecked(self._preview_auto_fit_enabled)
        self.act_preview_auto_fit.toggled.connect(self._set_preview_auto_fit_enabled)
        more_menu.addAction(self.act_preview_auto_fit)
        self.act_prompt_startup = QtGui.QAction("Prompt for image on startup", self)
        self.act_prompt_startup.setCheckable(True)
        self.act_prompt_startup.setChecked(self._prompt_for_image_on_startup)
        self.act_prompt_startup.toggled.connect(self._set_prompt_for_image_on_startup)
        more_menu.addAction(self.act_prompt_startup)
        self.toolbar_more_button.setMenu(more_menu)
        self.toolbar.addWidget(self.toolbar_more_button)

        self.toolbar.addSeparator()
        self._toolbar_busy_icon = QtWidgets.QLabel("")
        self._toolbar_busy_icon.setFixedSize(18, 18)
        self._toolbar_busy_icon.setVisible(False)
        self.toolbar.addWidget(self._toolbar_busy_icon)
        self._toolbar_busy_label = QtWidgets.QLabel("")
        self._toolbar_busy_label.setObjectName("warningLabel")
        self._toolbar_busy_label.setVisible(False)
        self.toolbar.addWidget(self._toolbar_busy_label)
        self._update_theme_action_text()

    def _update_theme_action_text(self) -> None:
        if hasattr(self, "act_theme"):
            text = "Theme: Light" if self._theme_mode == "light" else "Theme: Dark"
            self.act_theme.setText(text)

    def _set_preview_auto_fit_enabled(self, enabled: bool) -> None:
        self._preview_auto_fit_enabled = bool(enabled)
        self._request_ui_state_save()

    def _set_prompt_for_image_on_startup(self, enabled: bool) -> None:
        self._prompt_for_image_on_startup = bool(enabled)
        self._request_ui_state_save()

    def set_theme_mode(self, mode: str) -> None:
        mode_norm = str(mode or "light").strip().lower()
        if mode_norm not in {"light", "dark"}:
            mode_norm = "light"
        app = QtWidgets.QApplication.instance()
        if app is not None:
            apply_app_theme(app, mode_norm)
        self._theme_mode = mode_norm
        self._settings.setValue("ui/theme_mode", mode_norm)
        self._update_theme_action_text()
        self.status.showMessage(f"Theme: {mode_norm.title()}")

    def toggle_theme_mode(self) -> None:
        next_mode = "dark" if self._theme_mode == "light" else "light"
        self.set_theme_mode(next_mode)

    def _wire_preview_status_signals(self) -> None:
        self.preview_view.cursorWorldChanged.connect(self._on_preview_cursor_changed)
        self.preview_view.zoomChanged.connect(self._on_preview_zoom_changed)
        self._on_preview_zoom_changed(float(self.preview_view.transform().m11()))

    def _on_preview_cursor_changed(self, x: float, y: float) -> None:
        xm = x / max(1e-9, self.PREVIEW_SCALE)
        ym = y / max(1e-9, self.PREVIEW_SCALE)
        self.status_coords.setText(f"X: {xm:.3f} m | Y: {ym:.3f} m")

    def _on_preview_zoom_changed(self, scale: float) -> None:
        pct = max(1.0, float(scale) * 100.0)
        self.status_zoom.setText(f"Zoom: {pct:.0f}%")

    def _extract_dropped_image_path(self, mime_data: QtCore.QMimeData) -> str:
        if mime_data is None or not mime_data.hasUrls():
            return ""
        for url in mime_data.urls():
            if not url.isLocalFile():
                continue
            candidate = url.toLocalFile()
            _, ext = os.path.splitext(candidate)
            if ext.lower() in self._IMAGE_DROP_EXTS:
                return candidate
        return ""

    def can_accept_image_drop(self, mime_data: QtCore.QMimeData) -> bool:
        return bool(self._extract_dropped_image_path(mime_data))

    def handle_image_drop(self, mime_data: QtCore.QMimeData) -> bool:
        path = self._extract_dropped_image_path(mime_data)
        if not path:
            self.status.showMessage("Drop an image file (png, jpg, jpeg, bmp, webp, tif, tiff)")
            return False
        if not os.path.isfile(path):
            self.status.showMessage("Dropped image file was not found")
            return False
        if hasattr(self, "_accept_new_image_path"):
            return bool(self._accept_new_image_path(path, source="dropped"))
        return False

    def dragEnterEvent(self, event: QtGui.QDragEnterEvent) -> None:
        if self.can_accept_image_drop(event.mimeData()):
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event: QtGui.QDragMoveEvent) -> None:
        if self.can_accept_image_drop(event.mimeData()):
            event.acceptProposedAction()
            return
        super().dragMoveEvent(event)

    def dropEvent(self, event: QtGui.QDropEvent) -> None:
        if self.handle_image_drop(event.mimeData()):
            event.acceptProposedAction()
            return
        super().dropEvent(event)

    def _apply_numeric_validators(self) -> None:
        validator = QtGui.QDoubleValidator(bottom=-1e9, top=1e9, decimals=6, parent=self)
        validator.setNotation(QtGui.QDoubleValidator.Notation.StandardNotation)
        numeric_edits = [
            self.facade_w_edit,
            self.facade_h_edit,
            self.dpi_edit,
            self.offset_x_edit,
            self.offset_y_edit,
            self.custom_panel_w_edit,
            self.custom_panel_h_edit,
            self.panel_thickness_edit,
            self.flange_all_edit,
            self.cell_size_edit,
            self.min_size_edit,
            self.max_size_edit,
            self.gamma_edit,
            self.edge_margin_edit,
            self.size_step_custom_edit,
            self.spacing_edit,
            self.safety_min_web_edit,
            self.safety_mount_keepout_edit,
            self.safety_max_open_ratio_edit,
            self.safety_kerf_edit,
            self.sheet_width_edit,
            self.sheet_height_edit,
            self.mount_v_pitch_edit,
            self.mount_v_count_edit,
            self.mount_h_pitch_edit,
            self.mount_h_count_edit,
            self.mount_corner_keepout_edit,
            self.mount_edge_offset_edit,
            self.mount_numbering_text_size_edit,
            # Global edge clearances
            self.ec_top_edit,
            self.ec_bottom_edit,
            self.ec_left_edit,
            self.ec_right_edit,
        ]
        for edit in numeric_edits:
            edit.setValidator(validator)

        for pages_attr in ("mount_v_feature_pages", "mount_h_feature_pages"):
            for pages in getattr(self, pages_attr, {}).values():
                if not isinstance(pages, dict):
                    continue
                for widget in pages.values():
                    if isinstance(widget, QtWidgets.QLineEdit):
                        widget.setValidator(validator)

        self.facade_w_edit.setToolTip("meters (m)")
        self.facade_h_edit.setToolTip("meters (m)")
        self.offset_x_edit.setToolTip("millimeters (mm)")
        self.offset_y_edit.setToolTip("millimeters (mm)")
        self.custom_panel_w_edit.setToolTip("meters (m)")
        self.custom_panel_h_edit.setToolTip("meters (m)")
        self.flange_all_edit.setToolTip("millimeters (mm)")
        self.edge_margin_edit.setToolTip("millimeters (mm)")
        self.spacing_edit.setToolTip("millimeters (mm)")
        self.panel_thickness_edit.setToolTip("millimeters (mm)")
        self.cell_size_edit.setToolTip("millimeters (mm)")
        self.min_size_edit.setToolTip("millimeters (mm)")
        self.max_size_edit.setToolTip("millimeters (mm)")
        self.size_step_custom_edit.setToolTip("millimeters (mm)")

    def _build_ribbon(self):
        # Dock علوي ثابت للرِّبون
        self.ribbon_dock = QtWidgets.QDockWidget("", self)
        self.ribbon_dock.setTitleBarWidget(QtWidgets.QWidget())  # hide title bar
        self.ribbon_dock.setFeatures(QtWidgets.QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
        self.ribbon_dock.setAllowedAreas(QtCore.Qt.DockWidgetArea.TopDockWidgetArea)

        self.ribbon = RibbonWidget(self)

        # -------- Tab: Home --------
        tab_home = self.ribbon.add_tab("Home")

        grp_file = self.ribbon.add_group(tab_home, "File")
        btn_open = self.ribbon.add_button(
            grp_file, "Open Image", self.browse_image,
            tooltip="Open image (Ctrl+O)", big=True, shortcut="Ctrl+O"
        )
        btn_open.setIcon(self.style().standardIcon(QtWidgets.QStyle.StandardPixmap.SP_DirOpenIcon))

        grp_run = self.ribbon.add_group(tab_home, "Generation")
        btn_prev = self.ribbon.add_button(
            grp_run, "Preview", self.update_preview_only,
            tooltip="Preview (F5)", big=True, shortcut="F5"
        )
        btn_prev.setIcon(self.style().standardIcon(QtWidgets.QStyle.StandardPixmap.SP_BrowserReload))

        btn_svg = self.ribbon.add_button(
            grp_run, "SVG", self.export_svg_direct,
            tooltip="Export SVG", big=True
        )
        btn_svg.setIcon(self.style().standardIcon(QtWidgets.QStyle.StandardPixmap.SP_FileIcon))

        btn_dxf = self.ribbon.add_button(
            grp_run, "DXF", self.export_dxf_direct,
            tooltip="Export DXF", big=True
        )
        btn_dxf.setIcon(self.style().standardIcon(QtWidgets.QStyle.StandardPixmap.SP_FileIcon))

        grp_view = self.ribbon.add_group(tab_home, "View")
        self.ribbon.add_button(grp_view, "Fit", self.fit_preview, tooltip="Fit view (F)", shortcut="F")
        self.ribbon.add_button(grp_view, "Reset", self.reset_view, tooltip="Reset view")
        btn_3d = self.ribbon.add_button(
            grp_view,
            "3D View",
            self.open_3d_view,
            tooltip="Open folded 3D panel view",
        )
        btn_3d.setIcon(self.style().standardIcon(QtWidgets.QStyle.StandardPixmap.SP_TitleBarMaxButton))

        # -------- Tab: Output --------
        tab_out = self.ribbon.add_tab("Output")
        grp_export = self.ribbon.add_group(tab_out, "Export")
        self.ribbon.add_button(
            grp_export,
            "DXF Export",
            self.export_dxf_direct,
            tooltip="Force DXF using current Output tab settings",
            big=True,
        )
        self.ribbon.add_button(
            grp_export,
            "SVG Export",
            self.export_svg_direct,
            tooltip="Force SVG using current Output tab settings",
            big=True,
        )

        # -------- Tab: Tools --------
        tab_tools = self.ribbon.add_tab("Tools")
        grp_tools = self.ribbon.add_group(tab_tools, "Utilities")
        self.ribbon.add_button(grp_tools, "Clear Log", lambda: self.log_text.clear(), tooltip="Clear log window")
        self.ribbon.add_button(grp_tools, "Quick Preview", self.update_preview_only, tooltip="Same as Update Preview")

        self.ribbon_dock.setWidget(self.ribbon)
        self.addDockWidget(QtCore.Qt.DockWidgetArea.TopDockWidgetArea, self.ribbon_dock)

    def reset_view_transform_only(self):
        self.preview_view.resetTransform()
        self.fit_preview()
        self._on_preview_zoom_changed(float(self.preview_view.transform().m11()))
        self.status.showMessage("Preview view reset")

    def reset_view(self):
        self.reset_view_transform_only()

    def fit_preview(self):
        rect = self.preview_scene.itemsBoundingRect()
        if rect.isNull():
            return
        rect = rect.adjusted(-20, -20, 20, 20)
        self.preview_scene.setSceneRect(rect)
        self.preview_view.fitInView(rect, QtCore.Qt.AspectRatioMode.KeepAspectRatio)
        self._on_preview_zoom_changed(float(self.preview_view.transform().m11()))

    def on_view_mode_changed(self, index: int):
        text = self.view_mode_combo.currentText()
        self.view_mode = "Sheet" if "Sheet" in text else "Facade"
        self.log(f"Preview mode set to: {self.view_mode}")

