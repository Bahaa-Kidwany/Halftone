from __future__ import annotations

from PySide6 import QtWidgets, QtGui

from .paths import app_fonts_dir


THEME_LIGHT = "light"
THEME_DARK = "dark"


def _load_fonts() -> tuple[str, str]:
    fonts_to_try = [
        "Inter-Regular.ttf",
        "Inter-Medium.ttf",
        "Inter-SemiBold.ttf",
        "JetBrainsMono-Regular.ttf",
        "JetBrainsMono-Medium.ttf",
    ]
    loaded_families: set[str] = set()
    fonts_dir = app_fonts_dir()
    for font_name in fonts_to_try:
        font_path = fonts_dir / font_name
        if not font_path.exists():
            continue
        font_id = QtGui.QFontDatabase.addApplicationFont(str(font_path))
        if font_id >= 0:
            for family in QtGui.QFontDatabase.applicationFontFamilies(font_id):
                loaded_families.add(family)

    sans_family = "Inter" if "Inter" in loaded_families else "Segoe UI"
    mono_family = "JetBrains Mono" if "JetBrains Mono" in loaded_families else "Consolas"
    return sans_family, mono_family


def _theme_colors(mode: str) -> dict[str, str]:
    if mode == THEME_DARK:
        return {
            "bg": "#1A1A1B",
            "surface": "#2D2D30",
            "surface_alt": "#202124",
            "text": "#E7E7E8",
            "muted": "#AEB4BB",
            "border": "#3A3A3D",
            "accent": "#007ACC",
            "accent_soft": "#2295E3",
            "warn": "#F39C12",
            "log_bg": "#161719",
            "log_text": "#D4D4D4",
            "selection_text": "#FFFFFF",
            "button_hover": "#35353A",
            "button_pressed": "#242428",
        }
    return {
        "bg": "#F5F6F8",
        "surface": "#FFFFFF",
        "surface_alt": "#EEF1F5",
        "text": "#1E252E",
        "muted": "#4F5B68",
        "border": "#C8CED6",
        "accent": "#0A84D8",
        "accent_soft": "#2C97E0",
        "warn": "#C77C00",
        "log_bg": "#FBFCFD",
        "log_text": "#273342",
        "selection_text": "#FFFFFF",
        "button_hover": "#F0F5FA",
        "button_pressed": "#E2EDF8",
    }


def apply_app_theme(app: QtWidgets.QApplication, mode: str) -> str:
    mode_norm = str(mode or THEME_LIGHT).strip().lower()
    if mode_norm not in {THEME_LIGHT, THEME_DARK}:
        mode_norm = THEME_LIGHT
    colors = _theme_colors(mode_norm)

    app.setStyle("Fusion")
    sans_family, mono_family = _load_fonts()
    app.setFont(QtGui.QFont(sans_family, 9))

    app.setStyleSheet(
        f"""
        QWidget {{
            background: {colors["bg"]};
            color: {colors["text"]};
        }}
        QMainWindow::separator {{
            background: {colors["border"]};
            width: 1px;
            height: 1px;
        }}
        QToolBar {{
            background: {colors["surface_alt"]};
            border: 1px solid {colors["border"]};
            spacing: 4px;
            padding: 4px;
        }}
        QToolButton, QPushButton {{
            background: {colors["surface"]};
            color: {colors["text"]};
            border: 1px solid {colors["border"]};
            border-radius: 3px;
            padding: 5px 10px;
        }}
        QToolButton:hover, QPushButton:hover {{
            border: 1px solid {colors["accent"]};
            background: {colors["button_hover"]};
        }}
        QToolButton:pressed, QPushButton:pressed {{
            background: {colors["button_pressed"]};
            border-bottom: 2px solid {colors["accent"]};
        }}
        QLineEdit, QComboBox, QTextEdit, QListWidget, QStackedWidget, QGraphicsView {{
            background: {colors["surface"]};
            color: {colors["text"]};
            border: 1px solid {colors["border"]};
            border-radius: 3px;
            selection-background-color: {colors["accent"]};
            selection-color: {colors["selection_text"]};
        }}
        QLineEdit:focus, QComboBox:focus, QTextEdit:focus, QListWidget:focus {{
            border: 1px solid {colors["accent"]};
        }}
        QGroupBox {{
            background: {colors["surface_alt"]};
            border: 1px solid {colors["border"]};
            border-radius: 3px;
            margin-top: 8px;
            padding-top: 8px;
        }}
        QGroupBox::title {{
            subcontrol-origin: margin;
            left: 8px;
            padding: 0 4px;
            color: {colors["muted"]};
        }}
        QDockWidget {{
            titlebar-close-icon: none;
            titlebar-normal-icon: none;
        }}
        QDockWidget::title {{
            text-align: left;
            background: {colors["surface_alt"]};
            border: 1px solid {colors["border"]};
            padding: 5px 8px;
            color: {colors["muted"]};
        }}
        QListWidget::item {{
            border: 1px solid transparent;
            border-radius: 3px;
            padding: 6px;
            margin: 3px;
        }}
        QListWidget::item:selected {{
            background: {colors["accent"]};
            color: {colors["selection_text"]};
            border: 1px solid {colors["accent_soft"]};
        }}
        QListWidget::item:hover {{
            border: 1px solid {colors["accent"]};
        }}
        QTabWidget::pane {{
            border: none;
        }}
        QStatusBar {{
            background: {colors["surface_alt"]};
            color: {colors["muted"]};
            border-top: 1px solid {colors["border"]};
        }}
        QLabel#warningLabel {{
            color: {colors["warn"]};
        }}
        QLabel#sectionTitle {{
            color: {colors["text"]};
            font-weight: 600;
        }}
        QLabel#sectionHint {{
            color: {colors["muted"]};
            padding-bottom: 2px;
        }}
        QLabel#sectionBadge {{
            background: {colors["surface"]};
            color: {colors["accent"]};
            border: 1px solid {colors["accent"]};
            border-radius: 9px;
            padding: 1px 7px;
            font-size: 8pt;
            font-weight: 600;
        }}
        QLabel#dockTitleLabel {{
            color: {colors["muted"]};
            font-weight: 600;
        }}
        QToolButton#infoButton {{
            min-width: 18px;
            max-width: 18px;
            min-height: 18px;
            max-height: 18px;
            padding: 0px;
            border-radius: 9px;
            font-weight: 700;
        }}
        QToolButton#sectionToggle {{
            border: none;
            background: transparent;
            padding: 2px 0px;
            font-weight: 600;
        }}
        QToolButton#sectionToggle:hover {{
            border: none;
            background: transparent;
            color: {colors["accent"]};
        }}
        QToolButton#dockTitleButton {{
            padding: 3px 8px;
        }}
        QTextEdit#logOutput {{
            font-family: "{mono_family}";
            font-size: 9pt;
            background: {colors["log_bg"]};
            color: {colors["log_text"]};
        }}
        QLabel#statusMono {{
            font-family: "{mono_family}";
            color: {colors["muted"]};
            padding-left: 6px;
            padding-right: 6px;
        }}
        """
    )
    app.setProperty("app_theme_mode", mode_norm)
    return mode_norm


def apply_industrial_theme(app: QtWidgets.QApplication) -> None:
    apply_app_theme(app, THEME_DARK)
