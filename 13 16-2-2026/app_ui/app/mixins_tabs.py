from __future__ import annotations

from PySide6 import QtWidgets, QtCore

from app_ui.constants import SIZE_VIEW_MODE, EXPORT_MODE_ONE_FILE, EXPORT_MODE_MULTI_FILES
from app_ui.widgets.ui_helpers import CollapsibleSection, FormLabel, SectionIntro


class TabsMixin:
    def _add_info_row(self, form: QtWidgets.QFormLayout, text: str, widget, help_text: str, *, badge: str = "") -> None:
        form.addRow(FormLabel(text, help_text, badge=badge), widget)

    def _add_info_button_row(
        self,
        form: QtWidgets.QFormLayout,
        button: QtWidgets.QAbstractButton,
        help_text: str,
        *,
        badge: str = "",
    ) -> None:
        form.addRow(FormLabel(button.text(), help_text, badge=badge), button)

    def _add_group_intro(self, layout, title: str, description: str, *, badge: str) -> None:
        layout.addRow(SectionIntro(title, description, badge=badge))

    def _build_tab_image(self):
        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)

        grp = QtWidgets.QGroupBox("Image")
        gl = QtWidgets.QHBoxLayout(grp)
        gl.setSpacing(8)

        self.img_path_edit = QtWidgets.QLineEdit()
        self.img_path_edit.setPlaceholderText("Select image file...")
        btn = QtWidgets.QPushButton("Browse...")
        btn.clicked.connect(self.browse_image)

        intro = SectionIntro(
            "Image Source",
            "Choose the source image that will be cropped, placed, and converted into the halftone facade.",
            badge="Basic",
        )
        layout.addWidget(intro)

        gl.addWidget(self.img_path_edit)
        gl.addWidget(btn)

        layout.addWidget(grp)
        layout.addStretch(1)

        self._add_settings_page("left", "image", "Image", tab)

    def _build_tab_facade(self):
        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)
        layout.addWidget(
            SectionIntro(
                "Footprint",
                "Set the final footprint used by the crop dialog and preview. Image placement now lives in the crop popup, not in the main preview.",
                badge="Basic",
            )
        )

        grp = QtWidgets.QGroupBox("Crop & Footprint")
        form = QtWidgets.QFormLayout(grp)

        self.facade_w_edit = QtWidgets.QLineEdit("8.0")
        self.facade_h_edit = QtWidgets.QLineEdit("8.0")
        self.dpi_edit = QtWidgets.QLineEdit("30")
        self.offset_x_edit = QtWidgets.QLineEdit("0")
        self.offset_y_edit = QtWidgets.QLineEdit("0")
        self.edit_crop_button = QtWidgets.QPushButton("Edit Crop...")
        self.edit_crop_button.clicked.connect(self.edit_crop)

        self._add_info_row(
            form,
            "Footprint W (m):",
            self.facade_w_edit,
            "Final facade width in meters. This is the real-world width used by crop, preview, and export.",
        )
        self._add_info_row(
            form,
            "Footprint H (m):",
            self.facade_h_edit,
            "Final facade height in meters. This is the real-world height used by crop, preview, and export.",
        )
        self._add_info_row(
            form,
            "DPI:",
            self.dpi_edit,
            "Preview sampling density for fitting the cropped image into the facade footprint.",
        )
        form.addRow(self.edit_crop_button)

        advanced = CollapsibleSection(
            "Legacy placement offsets",
            description=(
                "These offsets are kept only for compatibility. The recommended workflow is to position and resize the image inside the crop popup."
            ),
            badge="Advanced",
            expanded=False,
        )
        advanced_form = QtWidgets.QFormLayout()
        advanced.content_layout.addLayout(advanced_form)
        self._add_info_row(
            advanced_form,
            "Offset X (mm):",
            self.offset_x_edit,
            "Legacy horizontal offset in millimeters. Keep at zero when using crop-based image placement.",
        )
        self._add_info_row(
            advanced_form,
            "Offset Y (mm):",
            self.offset_y_edit,
            "Legacy vertical offset in millimeters. Keep at zero when using crop-based image placement.",
        )

        self.move_image_checkbox = QtWidgets.QCheckBox("Legacy move image in preview")
        self.move_image_checkbox.setChecked(False)
        self.move_image_checkbox.setEnabled(False)
        self.offset_x_edit.setEnabled(False)
        self.offset_y_edit.setEnabled(False)
        self._add_info_button_row(
            advanced_form,
            self.move_image_checkbox,
            "Disabled by design. Image placement is now owned by the crop popup so the main preview stays focused on inspection.",
        )

        layout.addWidget(grp)
        layout.addWidget(advanced)
        layout.addStretch(1)

        self._add_settings_page("left", "facade", "Facade", tab)

    def _build_tab_panels(self):
        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)
        layout.addWidget(
            SectionIntro(
                "Panel Layout",
                "Choose how the facade is divided into panels before halftone holes and mounting features are generated.",
                badge="Basic",
            )
        )

        grp = QtWidgets.QGroupBox("Panels")
        form = QtWidgets.QFormLayout(grp)

        self.panel_mode_combo = QtWidgets.QComboBox()
        self.panel_mode_combo.addItems(["Symmetry", "Symmetry (Custom)", "Material Saving"])

        self.std_panel_combo = QtWidgets.QComboBox()
        self.std_panel_combo.addItems(["1 x 2", "1.25 x 2.5", "1.5 x 3", "Custom"])

        self.custom_panel_w_edit = QtWidgets.QLineEdit("1.0")
        self.custom_panel_h_edit = QtWidgets.QLineEdit("2.0")
        self.panel_thickness_edit = QtWidgets.QLineEdit("2.0")

        self._add_info_row(
            form,
            "Division Mode:",
            self.panel_mode_combo,
            "Symmetry keeps a balanced facade grid. Symmetry (Custom) forces all panels to be equal so net space sums exactly to facade size, while gross size fits standard panel. Material Saving aims for better stock usage.",
        )
        self._add_info_row(
            form,
            "Standard Panel:",
            self.std_panel_combo,
            "Pick a standard panel size or switch to Custom to enter your own width and height.",
        )
        self._add_info_row(
            form,
            "Custom W (m):",
            self.custom_panel_w_edit,
            "Custom panel width in meters, used only when Standard Panel is set to Custom.",
        )
        self._add_info_row(
            form,
            "Custom H (m):",
            self.custom_panel_h_edit,
            "Custom panel height in meters, used only when Standard Panel is set to Custom.",
        )
        self._add_info_row(
            form,
            "Panel thickness (mm):",
            self.panel_thickness_edit,
            "Physical panel thickness for 3D visualization and fabrication-related calculations.",
        )

        flange_grp = QtWidgets.QGroupBox("Edge Shifting / Flange")
        flange_form = QtWidgets.QFormLayout(flange_grp)
        self.flange_all_edit = QtWidgets.QLineEdit("50")
        self._add_info_row(
            flange_form,
            "All sides (mm):",
            self.flange_all_edit,
            "Uniform flange depth applied on all four panel sides.",
        )

        layout.addWidget(grp)
        layout.addWidget(flange_grp)
        layout.addStretch(1)

        self._add_settings_page("left", "panels", "Panels", tab)

    def _build_tab_halftone(self):
        inner = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(inner)
        layout.addWidget(
            SectionIntro(
                "Halftone Controls",
                "Start with the core halftone size controls, then open advanced sections only when you need finer behavior.",
                badge="Basic",
            )
        )

        grp = QtWidgets.QGroupBox("Halftone")
        form = QtWidgets.QFormLayout(grp)

        self.cell_size_edit = QtWidgets.QLineEdit("25")  # mm
        self.min_size_edit = QtWidgets.QLineEdit("3")    # mm
        self.max_size_edit = QtWidgets.QLineEdit("20")   # mm

        self.shape_combo = QtWidgets.QComboBox()
        self.shape_combo.addItems(["Circle", "Square", "Diamond", "Triangle", "Hexagon", "Star"])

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

        self.size_step_combo = QtWidgets.QComboBox()
        self.size_step_combo.addItems(["Free", "1.0 mm", "2.0 mm", "Custom"])
        self.size_step_combo.currentTextChanged.connect(self.on_size_step_mode_changed)

        self.size_step_custom_edit = QtWidgets.QLineEdit("0.5")
        self.size_step_custom_edit.setEnabled(False)
        self.size_step_custom_edit.setPlaceholderText("Custom step in mm")

        # Solid threshold slider (0..1) + editable numeric field.
        self.solid_threshold_slider = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self.solid_threshold_slider.setMinimum(0)
        self.solid_threshold_slider.setMaximum(100)
        self.solid_threshold_slider.setValue(100)
        self.solid_threshold_slider.setTickPosition(QtWidgets.QSlider.TickPosition.TicksBelow)
        self.solid_threshold_slider.setTickInterval(10)

        self.solid_threshold_spinbox = QtWidgets.QDoubleSpinBox()
        self.solid_threshold_spinbox.setRange(0.0, 1.0)
        self.solid_threshold_spinbox.setSingleStep(0.01)
        self.solid_threshold_spinbox.setDecimals(2)
        self.solid_threshold_spinbox.setValue(1.00)

        self.solid_threshold_slider.valueChanged.connect(self.on_solid_threshold_changed)
        self.solid_threshold_spinbox.valueChanged.connect(self.on_solid_threshold_spinbox_changed)

        solid_layout = QtWidgets.QHBoxLayout()
        solid_layout.addWidget(self.solid_threshold_slider)
        solid_layout.addWidget(self.solid_threshold_spinbox)

        self._add_info_row(
            form,
            "Cell size (mm):",
            self.cell_size_edit,
            "Base spacing of the halftone grid. Larger values produce fewer, larger cells.",
        )
        self._add_info_row(
            form,
            "Min size (mm):",
            self.min_size_edit,
            "Smallest hole or cutout size allowed in the halftone pattern.",
        )
        self._add_info_row(
            form,
            "Max size (mm):",
            self.max_size_edit,
            "Largest hole or cutout size allowed in the halftone pattern.",
        )
        self._add_info_row(
            form,
            "Shape:",
            self.shape_combo,
            "Default shape used for perforations unless another strategy overrides it.",
        )
        self._add_info_button_row(
            form,
            self.dark_big_checkbox,
            "When enabled, darker image areas produce bigger openings. Turn it off to invert that relationship.",
        )
        self._add_info_row(
            form,
            "Stock:",
            self.stock_combo,
            "Optional fabrication profile for laser or punch workflows.",
        )
        self._add_info_row(
            form,
            "Grid mode:",
            self.grid_mode_combo,
            "Square keeps aligned rows and columns. Staggered offsets rows for a denser visual pattern.",
        )
        self._add_info_row(
            form,
            "Solid:",
            solid_layout,
            "Threshold for keeping areas fully solid instead of perforating them.",
        )
        self._add_info_row(
            form,
            "Edge margin (mm):",
            self.edge_margin_edit,
            "Clear border kept near panel edges before the halftone starts.",
        )

        advanced_halftone = CollapsibleSection(
            "Advanced halftone tuning",
            description="Open for curve behavior, shape strategy, and stepped sizing controls that most users do not need every time.",
            badge="Advanced",
            expanded=False,
        )
        advanced_form = QtWidgets.QFormLayout()
        advanced_halftone.content_layout.addLayout(advanced_form)
        self._add_info_row(
            advanced_form,
            "Curve type:",
            self.curve_type_combo,
            "Controls how image brightness maps into perforation size. Gamma and S-curve give more tonal shaping than linear.",
        )
        self._add_info_row(
            advanced_form,
            "Gamma:",
            self.gamma_edit,
            "Only used by gamma-based tonal mapping. Higher values change contrast and tonal weighting.",
        )
        self._add_info_row(
            advanced_form,
            "Shape strategy:",
            self.shape_strategy_combo,
            "Single keeps one shape everywhere. Other strategies vary the shape across the image.",
        )
        self._add_info_row(
            advanced_form,
            "Size step:",
            self.size_step_combo,
            "Snaps hole sizes to discrete steps instead of allowing fully free sizing.",
        )
        self._add_info_row(
            advanced_form,
            "Custom step (mm):",
            self.size_step_custom_edit,
            "Custom increment used when Size step is set to Custom.",
        )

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

        self._add_info_button_row(
            form_safety,
            self.safety_enable_checkbox,
            "Turns on fabrication safety checks that warn about or correct risky geometry.",
        )
        self._add_info_row(
            form_safety,
            "Safety policy:",
            self.safety_policy_combo,
            "Choose whether the app only warns, tries to shrink or remove risky openings, or blocks the result.",
        )
        self._add_info_row(
            form_safety,
            "Min web (mm):",
            self.safety_min_web_edit,
            "Minimum material bridge that must remain between openings.",
        )
        self._add_info_row(
            form_safety,
            "Mount keepout (mm):",
            self.safety_mount_keepout_edit,
            "Extra clear distance preserved around mounting features.",
        )
        self._add_info_row(
            form_safety,
            "Max open ratio (0..1):",
            self.safety_max_open_ratio_edit,
            "Maximum proportion of a panel area that can be open.",
        )
        self._add_info_row(
            form_safety,
            "Kerf (mm):",
            self.safety_kerf_edit,
            "Expected cut width used when safety calculations need to account for material loss.",
        )

        safety_section = CollapsibleSection(
            "Fabrication safety",
            description="Production-focused safeguards for minimum webs, keepouts, open-area limits, and kerf compensation.",
            badge="Advanced",
            expanded=False,
        )
        safety_section.content_layout.addWidget(grp_safety)

        layout.addWidget(grp)
        layout.addWidget(advanced_halftone)
        layout.addWidget(safety_section)
        layout.addStretch(1)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        scroll.setWidget(inner)

        self._add_settings_page("left", "halftone", "Halftone", scroll)
        self.on_size_step_mode_changed(self.size_step_combo.currentText())
        self._apply_mode_controls_state()

    def _build_tab_mounting(self):
        # Wrapped in QScrollArea so the dock can scroll when the screen is
        # too short to show all three groups simultaneously.
        inner = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(inner)
        layout.addWidget(
            SectionIntro(
                "Mounting",
                "Configure mounting features by axis, then open the advanced section for export layers, numbering, and edge clearances.",
                badge="Basic",
            )
        )

        # ── Global enable checkbox & Auto-zoom ─────────────────────────────
        self.mount_enable_checkbox = QtWidgets.QCheckBox("Enable Mounting")
        self.mount_enable_checkbox.setChecked(False)
        self.mount_enable_checkbox.toggled.connect(self.on_mounting_enabled_changed)

        self.disable_auto_zoom_checkbox = QtWidgets.QCheckBox("Disable Auto-Zoom")
        self.disable_auto_zoom_checkbox.setChecked(not getattr(self, "_preview_auto_fit_enabled", True))
        self.disable_auto_zoom_checkbox.toggled.connect(self.on_disable_auto_zoom_toggled)

        checkboxes_widget = QtWidgets.QWidget()
        checkboxes_layout = QtWidgets.QHBoxLayout(checkboxes_widget)
        checkboxes_layout.setContentsMargins(0, 0, 0, 0)
        checkboxes_layout.setSpacing(20)
        checkboxes_layout.addWidget(self.mount_enable_checkbox)
        checkboxes_layout.addWidget(self.disable_auto_zoom_checkbox)
        checkboxes_layout.addStretch(1)

        enable_row = QtWidgets.QFormLayout()
        label = FormLabel(
            "Settings",
            "Enable panel mounting features or toggle preview auto-zoom.",
            badge="Basic",
        )
        enable_row.addRow(label, checkboxes_widget)
        layout.addLayout(enable_row)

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

        self._add_info_row(
            form_v,
            "Feature Type:",
            self.mount_v_feature_combo,
            "Choose the mounting feature used on the left and right edges.",
        )
        form_v.addRow(self.mount_v_feature_stack)
        self._add_info_row(
            form_v,
            "Placement:",
            self.mount_v_mode_combo,
            "Place features by a repeated pitch distance or by a total feature count.",
        )
        self._add_info_row(
            form_v,
            "Pitch (mm):",
            self.mount_v_pitch_edit,
            "Distance between mounting features when pitch mode is active.",
        )
        form_v.addRow("", self._initialize_mount_validation_for(
            self.mount_v_pitch_edit,
            rule="positive",
            field_name="Vertical pitch",
        ))
        self._add_info_row(
            form_v,
            "Count (N):",
            self.mount_v_count_edit,
            "Number of mounting features to distribute when count mode is active.",
        )
        form_v.addRow("", self._initialize_mount_validation_for(
            self.mount_v_count_edit,
            rule="positive_int",
            field_name="Vertical count",
            ))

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

        self._add_info_row(
            form_h,
            "Feature Type:",
            self.mount_h_feature_combo,
            "Choose the mounting feature used on the top and bottom edges.",
        )
        form_h.addRow(self.mount_h_feature_stack)
        self._add_info_row(
            form_h,
            "Placement:",
            self.mount_h_mode_combo,
            "Place features by a repeated pitch distance or by a total feature count.",
        )
        self._add_info_row(
            form_h,
            "Pitch (mm):",
            self.mount_h_pitch_edit,
            "Distance between mounting features when pitch mode is active.",
        )
        form_h.addRow("", self._initialize_mount_validation_for(
            self.mount_h_pitch_edit,
            rule="positive",
            field_name="Horizontal pitch",
        ))
        self._add_info_row(
            form_h,
            "Count (N):",
            self.mount_h_count_edit,
            "Number of mounting features to distribute when count mode is active.",
        )
        form_h.addRow("", self._initialize_mount_validation_for(
            self.mount_h_count_edit,
            rule="positive_int",
            field_name="Horizontal count",
        ))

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

        self._add_info_row(
            form_shared,
            "Reference:",
            self.mount_reference_combo,
            "Reference frame used to measure mounting offsets and placement.",
        )
        self._add_info_row(
            form_shared,
            "Sides:",
            sides_row,
            "Choose which panel sides are allowed to receive mounting features.",
        )
        self._add_info_row(
            form_shared,
            "Corner keepout (mm):",
            self.mount_corner_keepout_edit,
            "Safety margin kept clear near panel corners before placing mounting features.",
        )
        form_shared.addRow("", self._initialize_mount_validation_for(
            self.mount_corner_keepout_edit,
            rule="non_negative",
            field_name="Corner keepout",
        ))
        self._add_info_button_row(
            form_shared,
            self.mount_edge_offset_auto_checkbox,
            "Automatically derive a safe edge offset from the selected feature type and dimensions.",
        )
        self._add_info_row(
            form_shared,
            "Edge offset (mm):",
            self.mount_edge_offset_edit,
            "Manual offset from the edge when automatic edge offset is turned off.",
        )
        form_shared.addRow("", self._initialize_mount_validation_for(
            self.mount_edge_offset_edit,
            rule="non_negative",
            field_name="Edge offset",
        ))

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

        self._add_info_row(clear_form, "Top clearance (mm):", self.ec_top_edit, "Global no-feature zone on the top edge.")
        clear_form.addRow("", self._initialize_mount_validation_for(
            self.ec_top_edit,
            rule="non_negative",
            field_name="Top clearance",
        ))
        self._add_info_row(clear_form, "Bottom clearance (mm):", self.ec_bottom_edit, "Global no-feature zone on the bottom edge.")
        clear_form.addRow("", self._initialize_mount_validation_for(
            self.ec_bottom_edit,
            rule="non_negative",
            field_name="Bottom clearance",
        ))
        self._add_info_row(clear_form, "Left clearance (mm):", self.ec_left_edit, "Global no-feature zone on the left edge.")
        clear_form.addRow("", self._initialize_mount_validation_for(
            self.ec_left_edit,
            rule="non_negative",
            field_name="Left clearance",
        ))
        self._add_info_row(clear_form, "Right clearance (mm):", self.ec_right_edit, "Global no-feature zone on the right edge.")
        clear_form.addRow("", self._initialize_mount_validation_for(
            self.ec_right_edit,
            rule="non_negative",
            field_name="Right clearance",
        ))

        advanced_mounting = CollapsibleSection(
            "Advanced mounting options",
            description="Open for export layers, numbering, and edge clearances that are useful for production output but not always needed during setup.",
            badge="Advanced",
            expanded=False,
        )
        advanced_group = QtWidgets.QGroupBox("Export, Numbering, and Clearances")
        advanced_form = QtWidgets.QFormLayout(advanced_group)
        self._add_info_button_row(
            advanced_form,
            self.mount_export_mount_checkbox,
            "Include the MOUNT layer or group in exported output.",
        )
        self._add_info_button_row(
            advanced_form,
            self.mount_export_mark_checkbox,
            "Include the MARK layer or group in exported output.",
        )
        self._add_info_button_row(
            advanced_form,
            self.mount_numbering_checkbox,
            "Add panel numbering labels to help fabrication, packing, or installation.",
        )
        self._add_info_row(
            advanced_form,
            "Numbering position:",
            self.mount_numbering_corner_combo,
            "Choose where panel numbering text should appear when numbering is enabled.",
        )
        self._add_info_row(
            advanced_form,
            "Text size (mm):",
            self.mount_numbering_text_size_edit,
            "Numbering text height in millimeters.",
        )
        advanced_form.addRow("", self._initialize_mount_validation_for(
            self.mount_numbering_text_size_edit,
            rule="positive",
            field_name="Numbering text size",
        ))
        advanced_mounting.content_layout.addWidget(advanced_group)
        advanced_mounting.content_layout.addWidget(grp_clear)

        layout.addWidget(grp_v)
        layout.addWidget(grp_h)
        layout.addWidget(grp_shared)
        layout.addWidget(advanced_mounting)
        layout.addStretch(1)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        scroll.setWidget(inner)

        self._add_settings_page("left", "mounting", "Mounting", scroll)

        # Initialise dynamic states after all widgets exist.
        self.on_mount_v_feature_changed(self.mount_v_feature_combo.currentIndex())
        self.on_mount_h_feature_changed(self.mount_h_feature_combo.currentIndex())
        self.on_mounting_enabled_changed(self.mount_enable_checkbox.isChecked())
        self._wire_mounting_focus_controls()
        self._refresh_all_mount_validation_states()

    def _build_tab_output(self):

        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)
        layout.addWidget(
            SectionIntro(
                "Output",
                "Keep export destination and format visible. Open advanced sheet options only when you need nesting controls.",
                badge="Basic",
            )
        )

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

        self._add_info_row(
            form,
            "Output Dir:",
            out_dir_layout,
            "Folder where exported files will be written.",
        )
        self._add_info_row(
            form,
            "Format:",
            self.export_format_combo,
            "Primary export format used by the main Export button.",
        )
        self._add_info_row(
            form,
            "Mode:",
            self.export_mode_combo,
            "Choose one combined output file or separate files per panel.",
        )
        self._add_info_row(
            form,
            "Validation profile:",
            self.export_validation_profile_combo,
            "Design warns about issues. Production blocks unsafe exports.",
        )

        advanced_output = CollapsibleSection(
            "Sheet nesting options",
            description="Open for stock-sheet size, layout packing, spacing, and rotation settings.",
            badge="Advanced",
            expanded=False,
        )
        advanced_form = QtWidgets.QFormLayout()
        advanced_output.content_layout.addLayout(advanced_form)
        self._add_info_row(
            advanced_form,
            "Sheet layout:",
            self.sheet_layout_mode_combo,
            "Facade Grid keeps panel order. Save Material packs panels onto stock sheets.",
        )
        self._add_info_row(
            advanced_form,
            "Sheet width (mm):",
            self.sheet_width_edit,
            "Stock sheet width used for material-saving layouts.",
        )
        self._add_info_row(
            advanced_form,
            "Sheet height (mm):",
            self.sheet_height_edit,
            "Stock sheet height used for material-saving layouts.",
        )
        self._add_info_button_row(
            advanced_form,
            self.sheet_allow_rotate_checkbox,
            "Allow 90-degree rotation while packing panels on a stock sheet.",
        )
        self._add_info_row(
            advanced_form,
            "Spacing (mm):",
            self.spacing_edit,
            "Gap between panels in sheet view or packed export layouts.",
        )

        layout.addWidget(grp)
        layout.addWidget(advanced_output)

        self.export_button_tab = QtWidgets.QPushButton("Export")
        self.export_button_tab.setMinimumHeight(40)
        self.export_button_tab.setStyleSheet(
            "QPushButton { font-weight: bold; background-color: #1976D2; color: white; border-radius: 4px; font-size: 14px; }"
            "QPushButton:hover { background-color: #1565C0; }"
        )
        self.export_button_tab.clicked.connect(self.run_full_pipeline)
        layout.addWidget(self.export_button_tab)

        layout.addStretch(1)

        self._add_settings_page("left", "output", "Output", tab)

    def _build_tab_preview(self):
        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)
        layout.addWidget(
            SectionIntro(
                "Preview",
                "Switch between facade and sheet views. The center workspace handles zooming, scrolling, and panning.",
                badge="Basic",
            )
        )

        grp = QtWidgets.QGroupBox("Preview")
        h = QtWidgets.QHBoxLayout(grp)

        self.view_mode_combo = QtWidgets.QComboBox()
        self.view_mode_combo.addItems(["Facade View", "Sheet View"])
        self.view_mode_combo.currentIndexChanged.connect(self.on_view_mode_changed)

        self.render_mode_combo = QtWidgets.QComboBox()
        self.render_mode_combo.addItems(["Normal", SIZE_VIEW_MODE])

        self.show_blue_lines_checkbox = QtWidgets.QCheckBox("Show borders")
        self.show_blue_lines_checkbox.setChecked(True)

        h.addWidget(FormLabel("Preview mode:", "Switch between facade layout and sheet layout views."))
        h.addWidget(self.view_mode_combo)
        h.addSpacing(12)
        h.addWidget(FormLabel("Render mode:", "Normal shows the result directly. Size View color-codes hole sizes."))
        h.addWidget(self.render_mode_combo)
        h.addSpacing(12)
        h.addWidget(self.show_blue_lines_checkbox)
        h.addSpacing(12)
        h.addStretch(1)

        layout.addWidget(grp)
        layout.addStretch(1)

        self._add_settings_page("left", "preview", "Preview", tab)

    def on_disable_auto_zoom_toggled(self, checked: bool) -> None:
        self._preview_auto_fit_enabled = not checked
        if hasattr(self, "act_preview_auto_fit"):
            self.act_preview_auto_fit.blockSignals(True)
            self.act_preview_auto_fit.setChecked(not checked)
            self.act_preview_auto_fit.blockSignals(False)

