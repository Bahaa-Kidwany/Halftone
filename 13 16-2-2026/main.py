from PySide6 import QtCore, QtWidgets
from ui import HalftoneApp, apply_app_theme


if __name__ == "__main__":
    app = QtWidgets.QApplication([])
    settings = QtCore.QSettings("NestingHyperHalftone", "NestingHyperHalftone")
    theme_mode = str(settings.value("ui/theme_mode", "light")).strip().lower()
    if theme_mode not in {"light", "dark"}:
        theme_mode = "light"
    apply_app_theme(app, theme_mode)
    win = HalftoneApp()
    win.show()
    app.exec()
