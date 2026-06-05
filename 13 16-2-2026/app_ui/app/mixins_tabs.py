from __future__ import annotations

from PySide6 import QtWidgets, QtCore

from app_ui.constants import SIZE_VIEW_MODE, EXPORT_MODE_ONE_FILE, EXPORT_MODE_MULTI_FILES


class TabsMixin:
    def _build_tab_image(self):
        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)

        grp = QtWidgets.QGroupBox("Image")
        gl = QtWidgets.QHBoxLayout(grp)

        self.img_path_edit = QtWidgets.QLineEdit()
        self.img_path_edit.setPlaceholderText("Select image file...")
        btn = QtWidgets.QPushButton("Browse...")
        btn.clicked.connect(self.browse_image)

        gl.addWidget(self.img_path_edit)
        gl.addWidget(btn)

        layout.addWidget(grp)
        layout.addStretch(1)

        self._add_settings_page("left", "image", "Image", tab)

    def _build_tab_facade(self):
        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)

        grp = QtWidgets.QGroupBox("Crop & Footprint")
        form = QtWidgets.QFormLayout(grp)

        self.facade_w_edit = QtWidgets.QLineEdit("8.0")
        self.facade_h_edit = QtWidgets.QLineEdit("8.0")
        self.dpi_edit = QtWidgets.QLineEdit("30")
        self.offset_x_edit = QtWidgets.QLineEdit("0")
        self.offset_y_edit = QtWidgets.QLineEdit("0")
        self.image_fit_mode_combo = QtWidgets.QComboBox()
        self.image_fit_mode_combo.addItems(["Stretch/Squeeze", "Crop"])
        self.image_fit_mode_combo.setCurrentText("Stretch/Squeeze")
        self.edit_crop_button = QtWidgets.QPushButton("Edit Crop...")
        self.edit_crop_button.clicked.connect(self.edit_crop)

        form.addRow("Footprint W (m):", self.facade_w_edit)
        form.addRow("Footprint H (m):", self.facade_h_edit)
        form.addRow("Fit mode:", self.image_fit_mode_combo)
        form.addRow("DPI:", self.dpi_edit)
        form.addRow("Offset X (mm):", self.offset_x_edit)
        form.addRow("Offset Y (mm):", self.offset_y_edit)
        form.addRow(self.edit_crop_button)

        self.move_image_checkbox = QtWidgets.QCheckBox("Move image (no halftone)")
        self.move_image_checkbox.setChecked(False)
        form.addRow(self.move_image_checkbox)

        layout.addWidget(grp)
        layout.addStretch(1)

        self._add_settings_page("left", "facade", "Facade", tab)

    def _build_tab_panels(self):
        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)

        grp = QtWidgets.QGroupBox("Panels")
        form = QtWidgets.QFormLayout(grp)

        self.panel_mode_combo = QtWidgets.QComboBox()
        self.panel_mode_combo.addItems(["Symmetry", "Material Saving"])

        self.std_panel_combo = QtWidgets.QComboBox()
        self.std_panel_combo.addItems(["1 x 2", "1.25 x 2.5", "1.5 x 3", "Custom"])

        self.custom_panel_w_edit = QtWidgets.QLineEdit("1.0")
        self.custom_panel_h_edit = QtWidgets.QLineEdit("2.0")
        self.panel_thickness_edit = QtWidgets.QLineEdit("2.0")

        form.addRow("Division Mode:", self.panel_mode_combo)
        form.addRow("Standard Panel:", self.std_panel_combo)
        form.addRow("Custom W (m):", self.custom_panel_w_edit)
        form.addRow("Custom H (m):", self.custom_panel_h_edit)
        form.addRow("Panel thickness (mm):", self.panel_thickness_edit)

        flange_grp = QtWidgets.QGroupBox("Edge Shifting / Flange")
        flange_form = QtWidgets.QFormLayout(flange_grp)
        self.flange_all_edit = QtWidgets.QLineEdit("50")
        flange_form.addRow("All sides (mm):", self.flange_all_edit)

        layout.addWidget(grp)
        layout.addWidget(flange_grp)
        layout.addStretch(1)

        self._add_settings_page("left", "panels", "Panels", tab)

    def _build_tab_halftone(self):
        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)

        grp = QtWidgets.QGroupBox("Halftone")
        form = QtWidgets.QFormLayout(grp)

        self.cell_size_edit = QtWidgets.QLineEdit("25")  # mm
        self.min_size_edit = QtWidgets.QLineEdit("3")    # mm
        self.max_size_edit = QtWidgets.QLineEdit("20")   # mm

        self.shape_combo = QtWidgets.QComboBox()
        self.shape_combo.addItems(["Circle", "Square", "Diamond", "Triangle"])

        self.dark_big_checkbox = QtWidgets.QCheckBox("Dark = Big")
        self.dark_big_checkbox.setChecked(True)

        self.stock_combo = QtWidgets.QComboBox()
        self.stock_combo.addItems(["Off", "Laser", "Punch"])

        self.curve_type_combo = QtWidgets.QComboBox()
        self.curve_type_combo.addItems(["linear", "gamma", "s_curve"])

        self.gamma_edit = QtWidgets.QLineEdit("1.5")

        self.grid_mode_combo = QtWidgets.QComboBox()
        self.grid_mode_combo.addItems(["square", "staggered"])

        self.shape_strategy_combo = QtWidgets.QComboBox()
        self.shape_strategy_combo.addItems(["single", "by_brightness", "random"])

        self.edge_margin_edit = QtWidgets.QLineEdit("10")  # mm

        self.fast_preview_checkbox = QtWidgets.QCheckBox("Fast preview (crop)")
        self.fast_preview_checkbox.setChecked(False)

        self.size_step_combo = QtWidgets.QComboBox()
        self.size_step_combo.addItems(["Free", "1.0 mm", "2.0 mm", "Custom"])
        self.size_step_combo.currentTextChanged.connect(self.on_size_step_mode_changed)

        self.size_step_custom_edit = QtWidgets.QLineEdit("0.5")
        self.size_step_custom_edit.setEnabled(False)
        self.size_step_custom_edit.setPlaceholderText("Custom step in mm")

        # Solid threshold slider (0..1)
        self.solid_threshold_slider = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self.solid_threshold_slider.setMinimum(0)
        self.solid_threshold_slider.setMaximum(100)
        self.solid_threshold_slider.setValue(100)
        self.solid_threshold_slider.setTickPosition(QtWidgets.QSlider.TickPosition.TicksBelow)
        self.solid_threshold_slider.setTickInterval(10)

        self.solid_threshold_label = QtWidgets.QLabel("Solid threshold: 1.00")
        self.solid_threshold_slider.valueChanged.connect(self.on_solid_threshold_changed)

        solid_layout = QtWidgets.QHBoxLayout()
        solid_layout.addWidget(self.solid_threshold_slider)
        solid_layout.addWidget(self.solid_threshold_label)

        form.addRow("Cell size (mm):", self.cell_size_edit)
        form.addRow("Min size (mm):", self.min_size_edit)
        form.addRow("Max size (mm):", self.max_size_edit)
        form.addRow("Shape:", self.shape_combo)
        form.addRow(self.dark_big_checkbox)
        form.addRow("Stock:", self.stock_combo)
        form.addRow("Curve type:", self.curve_type_combo)
        form.addRow("Gamma:", self.gamma_edit)
        form.addRow("Grid mode:", self.grid_mode_combo)
        form.addRow("Shape strategy:", self.shape_strategy_combo)
        form.addRow("Solid:", solid_layout)
        form.addRow("Edge margin (mm):", self.edge_margin_edit)
        form.addRow(self.fast_preview_checkbox)
        form.addRow("Size step:", self.size_step_combo)
        form.addRow("Custom step (mm):", self.size_step_custom_edit)

        grp_mode = QtWidgets.QGroupBox("Algorithm Mode")
        form_mode = QtWidgets.QFormLayout(grp_mode)

        self.mode_select_combo = QtWidgets.QComboBox()
        self.mode_select_combo.addItems(["Balanced", "Smooth Photo", "Exact Tone"])
        self.mode_select_combo.currentTextChanged.connect(lambda _: self._apply_mode_controls_state())

        self.mode_auto_select_checkbox = QtWidgets.QCheckBox("Auto select mode")
        self.mode_auto_select_checkbox.setChecked(False)
        self.mode_auto_select_checkbox.toggled.connect(lambda _: self._apply_mode_controls_state())

        self.mode_lock_checkbox = QtWidgets.QCheckBox("Lock selected mode")
        self.mode_lock_checkbox.setChecked(False)
        self.mode_lock_checkbox.toggled.connect(lambda _: self._apply_mode_controls_state())

        self.mode_hint_label = QtWidgets.QLabel("")
        self.mode_hint_label.setWordWrap(True)

        form_mode.addRow("Mode:", self.mode_select_combo)
        form_mode.addRow(self.mode_auto_select_checkbox)
        form_mode.addRow(self.mode_lock_checkbox)
        form_mode.addRow("Hint:", self.mode_hint_label)

        grp_safety = QtWidgets.QGroupBox("Fabrication Safety")
        form_safety = QtWidgets.QFormLayout(grp_safety)

        self.safety_enable_checkbox = QtWidgets.QCheckBox("Enable safety validation")
        self.safety_enable_checkbox.setChecked(False)
        self.safety_enable_checkbox.toggled.connect(lambda _: self._apply_mode_controls_state())

        self.safety_policy_combo = QtWidgets.QComboBox()
        self.safety_policy_combo.addItems(["Warn", "Auto-Shrink", "Auto-Remove", "Fail"])

        self.safety_min_web_edit = QtWidgets.QLineEdit("0.0")
        self.safety_mount_keepout_edit = QtWidgets.QLineEdit("0.0")
        self.safety_max_open_ratio_edit = QtWidgets.QLineEdit("1.0")
        self.safety_kerf_edit = QtWidgets.QLineEdit("0.0")

        form_safety.addRow(self.safety_enable_checkbox)
        form_safety.addRow("Safety policy:", self.safety_policy_combo)
        form_safety.addRow("Min web (mm):", self.safety_min_web_edit)
        form_safety.addRow("Mount keepout (mm):", self.safety_mount_keepout_edit)
        form_safety.addRow("Max open ratio (0..1):", self.safety_max_open_ratio_edit)
        form_safety.addRow("Kerf (mm):", self.safety_kerf_edit)

        layout.addWidget(grp)
        layout.addWidget(grp_mode)
        layout.addWidget(grp_safety)
        layout.addStretch(1)

        self._add_settings_page("right", "halftone", "Halftone", tab)
        self.on_size_step_mode_changed(self.size_step_combo.currentText())
        self._apply_mode_controls_state()

    def _build_tab_mounting(self):
        # Wrapped in QScrollArea so the dock can scroll when the screen is
        # too short to show all three groups simultaneously.
        inner = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(inner)

        # ── Global enable checkbox ─────────────────────────────────────────
        self.mount_enable_checkbox = QtWidgets.QCheckBox("Enable Mounting")
        self.mount_enable_checkbox.setChecked(False)
        self.mount_enable_checkbox.toggled.connect(self.on_mounting_enabled_changed)
        layout.addWidget(self.mount_enable_checkbox)

        # ── Vertical axis group (Left / Right) ─────────────────────────────
        grp_v = QtWidgets.QGroupBox("Left / Right Mounting  (Vertical Axis)")
        form_v = QtWidgets.QFormLayout(grp_v)

        self.mount_v_feature_combo = QtWidgets.QComboBox()
        self.mount_v_feature_combo.addItems(["None", "Hole", "Slot", "Tab", "L-Shape Slot"])
        self.mount_v_feature_combo.currentIndexChanged.connect(self.on_mount_v_feature_changed)

        self.mount_v_feature_stack = QtWidgets.QStackedWidget()
        self.mount_v_feature_pages: dict[str, dict[str, QtWidgets.QWidget]] = {}
        for key in ["none", "hole", "slot", "tab", "l_slot"]:
            page_widget, widgets = self._create_mount_dim_page(key)
            self.mount_v_feature_pages[key] = widgets
            self.mount_v_feature_stack.addWidget(page_widget)

        self.mount_v_mode_combo = QtWidgets.QComboBox()
        self.mount_v_mode_combo.addItems(["Pitch (mm)", "Count (N)"])
        self.mount_v_pitch_edit = QtWidgets.QLineEdit("300")
        self.mount_v_count_edit = QtWidgets.QLineEdit("4")
        self.mount_v_count_edit.setEnabled(False)
        self.mount_v_mode_combo.currentTextChanged.connect(
            lambda _: self._apply_mount_v_axis_state()
        )

        form_v.addRow("Feature Type:", self.mount_v_feature_combo)
        form_v.addRow(self.mount_v_feature_stack)
        form_v.addRow("Placement:", self.mount_v_mode_combo)
        form_v.addRow("Pitch (mm):", self.mount_v_pitch_edit)
        form_v.addRow("Count (N):", self.mount_v_count_edit)

        # ── Horizontal axis group (Top / Bottom) ───────────────────────────
        grp_h = QtWidgets.QGroupBox("Top / Bottom Mounting  (Horizontal Axis)")
        form_h = QtWidgets.QFormLayout(grp_h)

        self.mount_h_feature_combo = QtWidgets.QComboBox()
        self.mount_h_feature_combo.addItems(["None", "Hole", "Slot", "Tab", "L-Shape Slot"])
        self.mount_h_feature_combo.currentIndexChanged.connect(self.on_mount_h_feature_changed)

        self.mount_h_feature_stack = QtWidgets.QStackedWidget()
        self.mount_h_feature_pages: dict[str, dict[str, QtWidgets.QWidget]] = {}
        for key in ["none", "hole", "slot", "tab", "l_slot"]:
            page_widget, widgets = self._create_mount_dim_page(key)
            self.mount_h_feature_pages[key] = widgets
            self.mount_h_feature_stack.addWidget(page_widget)

        self.mount_h_mode_combo = QtWidgets.QComboBox()
        self.mount_h_mode_combo.addItems(["Pitch (mm)", "Count (N)"])
        self.mount_h_pitch_edit = QtWidgets.QLineEdit("300")
        self.mount_h_count_edit = QtWidgets.QLineEdit("4")
        self.mount_h_count_edit.setEnabled(False)
        self.mount_h_mode_combo.currentTextChanged.connect(
            lambda _: self._apply_mount_h_axis_state()
        )

        form_h.addRow("Feature Type:", self.mount_h_feature_combo)
        form_h.addRow(self.mount_h_feature_stack)
        form_h.addRow("Placement:", self.mount_h_mode_combo)
        form_h.addRow("Pitch (mm):", self.mount_h_pitch_edit)
        form_h.addRow("Count (N):", self.mount_h_count_edit)

        # ── Shared Settings ────────────────────────────────────────────────
        grp_shared = QtWidgets.QGroupBox("Shared Mounting Settings")
        form_shared = QtWidgets.QFormLayout(grp_shared)

        self.mount_reference_combo = QtWidgets.QComboBox()
        self.mount_reference_combo.addItems(["FLANGE", "GROSS", "NET"])
        self.mount_reference_combo.setCurrentText("FLANGE")

        self.mount_side_left   = QtWidgets.QCheckBox("L")
        self.mount_side_right  = QtWidgets.QCheckBox("R")
        self.mount_side_top    = QtWidgets.QCheckBox("T")
        self.mount_side_bottom = QtWidgets.QCheckBox("B")
        for cb in (self.mount_side_left, self.mount_side_right,
                   self.mount_side_top, self.mount_side_bottom):
            cb.setChecked(True)
        sides_row = QtWidgets.QHBoxLayout()
        for cb in (self.mount_side_left, self.mount_side_right,
                   self.mount_side_top, self.mount_side_bottom):
            sides_row.addWidget(cb)
        sides_row.addStretch(1)

        self.mount_corner_keepout_edit = QtWidgets.QLineEdit("30")
        self.mount_edge_offset_auto_checkbox = QtWidgets.QCheckBox("Auto edge offset")
        self.mount_edge_offset_auto_checkbox.setChecked(True)
        self.mount_edge_offset_edit = QtWidgets.QLineEdit("0")
        self.mount_edge_offset_edit.setEnabled(False)
        self.mount_edge_offset_auto_checkbox.toggled.connect(
            lambda _: self._apply_mount_shared_state()
        )

        self.mount_export_mount_checkbox = QtWidgets.QCheckBox("Export MOUNT layer/group")
        self.mount_export_mount_checkbox.setChecked(True)
        self.mount_export_mark_checkbox  = QtWidgets.QCheckBox("Export MARK layer/group")
        self.mount_export_mark_checkbox.setChecked(False)

        self.mount_numbering_checkbox = QtWidgets.QCheckBox("Panel numbering")
        self.mount_numbering_checkbox.setChecked(False)
        self.mount_numbering_corner_combo = QtWidgets.QComboBox()
        self.mount_numbering_corner_combo.addItems([
            "Top Center (Safe)", "Bottom Center (Safe)",
            "Left Center (Safe)", "Right Center (Safe)",
            "Near Features (Safe)",
            "Top Left", "Top Right", "Bottom Left", "Bottom Right",
        ])
        self.mount_numbering_corner_combo.setCurrentText("Top Center (Safe)")
        self.mount_numbering_text_size_edit = QtWidgets.QLineEdit("6")
        self.mount_numbering_corner_combo.setEnabled(False)
        self.mount_numbering_text_size_edit.setEnabled(False)
        self.mount_numbering_checkbox.toggled.connect(
            lambda _: self._apply_mount_shared_state()
        )

        form_shared.addRow("Reference:", self.mount_reference_combo)
        form_shared.addRow("Sides:", sides_row)
        form_shared.addRow("Corner keepout (mm):", self.mount_corner_keepout_edit)
        form_shared.addRow(self.mount_edge_offset_auto_checkbox)
        form_shared.addRow("Edge offset (mm):", self.mount_edge_offset_edit)
        form_shared.addRow(self.mount_export_mount_checkbox)
        form_shared.addRow(self.mount_export_mark_checkbox)
        form_shared.addRow(self.mount_numbering_checkbox)
        form_shared.addRow("Numbering position:", self.mount_numbering_corner_combo)
        form_shared.addRow("Text size (mm):", self.mount_numbering_text_size_edit)

        # ── Global Edge Clearances (unchanged) ─────────────────────────────
        grp_clear = QtWidgets.QGroupBox("Edge Clearances (Global)")
        grp_clear.setToolTip(
            "Tangential no-feature zone at each panel edge.\n"
            "Applies to ALL feature types and overrides the Corner Keepout\n"
            "on the corresponding axis."
        )
        clear_form = QtWidgets.QFormLayout(grp_clear)

        self.ec_top_edit    = QtWidgets.QLineEdit("0")
        self.ec_bottom_edit = QtWidgets.QLineEdit("0")
        self.ec_left_edit   = QtWidgets.QLineEdit("0")
        self.ec_right_edit  = QtWidgets.QLineEdit("0")
        for w in (self.ec_top_edit, self.ec_bottom_edit,
                  self.ec_left_edit, self.ec_right_edit):
            w.setToolTip("Clearance in millimetres (mm)")

        clear_form.addRow("Top clearance (mm):",    self.ec_top_edit)
        clear_form.addRow("Bottom clearance (mm):", self.ec_bottom_edit)
        clear_form.addRow("Left clearance (mm):",   self.ec_left_edit)
        clear_form.addRow("Right clearance (mm):",  self.ec_right_edit)

        layout.addWidget(grp_v)
        layout.addWidget(grp_h)
        layout.addWidget(grp_shared)
        layout.addWidget(grp_clear)
        layout.addStretch(1)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        scroll.setWidget(inner)

        self._add_settings_page("right", "mounting", "Mounting", scroll)

        # Initialise dynamic states after all widgets exist.
        self.on_mount_v_feature_changed(self.mount_v_feature_combo.currentIndex())
        self.on_mount_h_feature_changed(self.mount_h_feature_combo.currentIndex())
        self.on_mounting_enabled_changed(self.mount_enable_checkbox.isChecked())

    def _build_tab_output(self):

        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)

        grp = QtWidgets.QGroupBox("Output")
        form = QtWidgets.QFormLayout(grp)

        self.output_dir_edit = QtWidgets.QLineEdit()
        out_browse_btn = QtWidgets.QPushButton("Browse...")
        out_browse_btn.clicked.connect(self.browse_output)

        out_dir_layout = QtWidgets.QHBoxLayout()
        out_dir_layout.addWidget(self.output_dir_edit)
        out_dir_layout.addWidget(out_browse_btn)

        self.export_format_combo = QtWidgets.QComboBox()
        self.export_format_combo.addItems(["SVG", "DXF"])

        self.export_mode_combo = QtWidgets.QComboBox()
        self.export_mode_combo.addItems([EXPORT_MODE_ONE_FILE, EXPORT_MODE_MULTI_FILES])

        self.export_validation_profile_combo = QtWidgets.QComboBox()
        self.export_validation_profile_combo.addItems(["Design", "Production"])
        self.export_validation_profile_combo.setToolTip(
            "Design: warning-only validation report. "
            "Production: blocks export if safety violations are found."
        )

        self.sheet_layout_mode_combo = QtWidgets.QComboBox()
        self.sheet_layout_mode_combo.addItems(["Facade Grid", "Save Material"])
        self.sheet_layout_mode_combo.setToolTip(
            "Facade Grid keeps original row/col placement. "
            "Save Material packs panel rectangles on a stock sheet."
        )
        self.sheet_width_edit = QtWidgets.QLineEdit("3000")
        self.sheet_height_edit = QtWidgets.QLineEdit("1500")
        self.sheet_allow_rotate_checkbox = QtWidgets.QCheckBox("Allow 90° rotation")
        self.sheet_allow_rotate_checkbox.setChecked(True)

        self.spacing_edit = QtWidgets.QLineEdit("100")

        form.addRow("Output Dir:", out_dir_layout)
        form.addRow("Format:", self.export_format_combo)
        form.addRow("Mode:", self.export_mode_combo)
        form.addRow("Validation profile:", self.export_validation_profile_combo)
        form.addRow("Sheet layout:", self.sheet_layout_mode_combo)
        form.addRow("Sheet width (mm):", self.sheet_width_edit)
        form.addRow("Sheet height (mm):", self.sheet_height_edit)
        form.addRow(self.sheet_allow_rotate_checkbox)
        form.addRow("Spacing (mm):", self.spacing_edit)

        layout.addWidget(grp)
        layout.addStretch(1)

        self._add_settings_page("right", "output", "Output", tab)

    def _build_tab_preview(self):
        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)

        grp = QtWidgets.QGroupBox("Preview")
        h = QtWidgets.QHBoxLayout(grp)

        self.view_mode_combo = QtWidgets.QComboBox()
        self.view_mode_combo.addItems(["Facade View", "Sheet View"])
        self.view_mode_combo.currentIndexChanged.connect(self.on_view_mode_changed)

        self.render_mode_combo = QtWidgets.QComboBox()
        self.render_mode_combo.addItems(["Normal", SIZE_VIEW_MODE])

        h.addWidget(QtWidgets.QLabel("Preview mode:"))
        h.addWidget(self.view_mode_combo)
        h.addSpacing(12)
        h.addWidget(QtWidgets.QLabel("Render mode:"))
        h.addWidget(self.render_mode_combo)
        h.addStretch(1)

        layout.addWidget(grp)
        layout.addStretch(1)

        self._add_settings_page("right", "preview", "Preview", tab)

