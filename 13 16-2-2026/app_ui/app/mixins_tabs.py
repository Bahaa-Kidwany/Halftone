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

        grp = QtWidgets.QGroupBox("Facade")
        form = QtWidgets.QFormLayout(grp)

        self.facade_w_edit = QtWidgets.QLineEdit("8.0")
        self.facade_h_edit = QtWidgets.QLineEdit("8.0")
        self.dpi_edit = QtWidgets.QLineEdit("30")
        self.offset_x_edit = QtWidgets.QLineEdit("0")
        self.offset_y_edit = QtWidgets.QLineEdit("0")

        form.addRow("Width (m):", self.facade_w_edit)
        form.addRow("Height (m):", self.facade_h_edit)
        form.addRow("DPI:", self.dpi_edit)
        form.addRow("Offset X (mm):", self.offset_x_edit)
        form.addRow("Offset Y (mm):", self.offset_y_edit)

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

        layout.addWidget(grp)
        layout.addStretch(1)

        self._add_settings_page("right", "halftone", "Halftone", tab)
        self.on_size_step_mode_changed(self.size_step_combo.currentText())

    def _build_tab_mounting(self):
        # Inner content widget — wrapped in QScrollArea so the dock can scroll
        # when the screen is too short to show all fields (e.g. with the Log dock open).
        inner = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(inner)

        grp_main = QtWidgets.QGroupBox("Mounting")
        form_main = QtWidgets.QFormLayout(grp_main)

        self.mount_enable_checkbox = QtWidgets.QCheckBox("Enable Mounting")
        self.mount_enable_checkbox.setChecked(False)
        self.mount_enable_checkbox.toggled.connect(self.on_mounting_enabled_changed)

        self.mount_feature_type_combo = QtWidgets.QComboBox()
        self.mount_feature_type_combo.addItems(["Hole", "Slot", "Tab", "L-Shape Slot"])
        self.mount_feature_type_combo.currentIndexChanged.connect(self.on_mount_feature_type_changed)

        self.mount_feature_stack = QtWidgets.QStackedWidget()
        self.mount_feature_pages: dict[str, dict[str, QtWidgets.QWidget]] = {}

        for key in ["hole", "slot", "tab", "l_slot"]:
            page_widget, widgets = self._create_mount_feature_page(key)
            self.mount_feature_pages[key] = widgets
            self.mount_feature_stack.addWidget(page_widget)

        form_main.addRow(self.mount_enable_checkbox)
        form_main.addRow("Feature Type:", self.mount_feature_type_combo)
        form_main.addRow(self.mount_feature_stack)

        # --- Global Edge Clearance Group ---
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
        for w in (self.ec_top_edit, self.ec_bottom_edit, self.ec_left_edit, self.ec_right_edit):
            w.setToolTip("Clearance in millimetres (mm)")

        clear_form.addRow("Top clearance (mm):",    self.ec_top_edit)
        clear_form.addRow("Bottom clearance (mm):", self.ec_bottom_edit)
        clear_form.addRow("Left clearance (mm):",   self.ec_left_edit)
        clear_form.addRow("Right clearance (mm):",  self.ec_right_edit)

        layout.addWidget(grp_main)
        layout.addWidget(grp_clear)
        layout.addStretch(1)

        # Wrap in QScrollArea — prevents clipping when the dock is shorter than the content
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        scroll.setWidget(inner)

        self._add_settings_page("right", "mounting", "Mounting", scroll)
        self.on_mount_feature_type_changed(self.mount_feature_type_combo.currentIndex())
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

        self.spacing_edit = QtWidgets.QLineEdit("100")

        form.addRow("Output Dir:", out_dir_layout)
        form.addRow("Format:", self.export_format_combo)
        form.addRow("Mode:", self.export_mode_combo)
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

