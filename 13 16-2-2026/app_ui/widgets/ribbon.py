from __future__ import annotations

from PySide6 import QtWidgets, QtCore, QtGui


class RibbonWidget(QtWidgets.QTabWidget):
    """
    Simple SolidWorks-like Ribbon:
    Tabs -> Groups -> ToolButtons
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDocumentMode(True)
        self.setMovable(False)
        self.setUsesScrollButtons(True)

        # Height مشابه للرِّبون
        self.setMinimumHeight(120)
        self.setMaximumHeight(150)

    def add_tab(self, title: str) -> QtWidgets.QWidget:
        tab = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(tab)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(14)
        tab._ribbon_layout = layout  # attach
        self.addTab(tab, title)
        return tab

    def add_group(self, tab: QtWidgets.QWidget, title: str) -> QtWidgets.QGroupBox:
        layout: QtWidgets.QHBoxLayout = tab._ribbon_layout
        grp = QtWidgets.QGroupBox(title)
        grp_layout = QtWidgets.QVBoxLayout(grp)
        grp_layout.setContentsMargins(10, 10, 10, 10)
        grp_layout.setSpacing(6)

        layout.addWidget(grp)
        return grp

    def add_button(
        self,
        group: QtWidgets.QGroupBox,
        text: str,
        callback,
        tooltip: str = "",
        big: bool = False,
        shortcut: str | None = None
    ) -> QtWidgets.QToolButton:
        btn = QtWidgets.QToolButton()
        btn.setText(text)
        btn.setToolTip(tooltip or text)
        btn.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        btn.setIcon(self.style().standardIcon(QtWidgets.QStyle.StandardPixmap.SP_ArrowRight))

        if big:
            btn.setMinimumWidth(90)
            btn.setMinimumHeight(72)
        else:
            btn.setMinimumWidth(80)
            btn.setMinimumHeight(54)

        btn.clicked.connect(callback)

        if shortcut:
            act = QtGui.QAction(btn)
            act.setShortcut(QtGui.QKeySequence(shortcut))
            act.triggered.connect(callback)
            btn.addAction(act)
            btn.setShortcutEnabled(True)

        group.layout().addWidget(btn)
        return btn

