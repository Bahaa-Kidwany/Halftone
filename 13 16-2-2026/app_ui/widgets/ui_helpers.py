from __future__ import annotations

from PySide6 import QtCore, QtWidgets


class InfoButton(QtWidgets.QToolButton):
    def __init__(self, text: str, parent=None):
        super().__init__(parent)
        self.setText("i")
        self.setObjectName("infoButton")
        self.setCursor(QtCore.Qt.CursorShape.WhatsThisCursor)
        self.setAutoRaise(True)
        self.setToolTip(text)
        self.setFixedSize(18, 18)


class FormLabel(QtWidgets.QWidget):
    def __init__(
        self,
        text: str,
        help_text: str = "",
        *,
        badge: str = "",
        parent=None,
    ):
        super().__init__(parent)
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.label = QtWidgets.QLabel(text, self)
        self.label.setWordWrap(True)
        layout.addWidget(self.label, 0)

        self.badge_label: QtWidgets.QLabel | None = None
        if badge:
            self.badge_label = QtWidgets.QLabel(badge, self)
            self.badge_label.setObjectName("sectionBadge")
            layout.addWidget(self.badge_label, 0)

        if help_text:
            self.info_button = InfoButton(help_text, self)
            layout.addWidget(self.info_button, 0)
        else:
            self.info_button = None
        layout.addStretch(1)


class SectionIntro(QtWidgets.QWidget):
    def __init__(
        self,
        title: str,
        description: str,
        *,
        badge: str = "",
        parent=None,
    ):
        super().__init__(parent)
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(3)

        header = QtWidgets.QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(6)

        title_label = QtWidgets.QLabel(title, self)
        title_label.setObjectName("sectionTitle")
        header.addWidget(title_label, 0)

        if badge:
            badge_label = QtWidgets.QLabel(badge, self)
            badge_label.setObjectName("sectionBadge")
            header.addWidget(badge_label, 0)

        header.addWidget(InfoButton(description, self), 0)
        header.addStretch(1)
        root.addLayout(header)

        body = QtWidgets.QLabel(description, self)
        body.setObjectName("sectionHint")
        body.setWordWrap(True)
        root.addWidget(body)


class CollapsibleSection(QtWidgets.QWidget):
    def __init__(
        self,
        title: str,
        *,
        description: str = "",
        badge: str = "Advanced",
        expanded: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self._expanded = bool(expanded)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(4)

        header_row = QtWidgets.QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(6)

        self.toggle_button = QtWidgets.QToolButton(self)
        self.toggle_button.setObjectName("sectionToggle")
        self.toggle_button.setToolButtonStyle(
            QtCore.Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        self.toggle_button.setCheckable(True)
        self.toggle_button.setChecked(self._expanded)
        self.toggle_button.setArrowType(
            QtCore.Qt.ArrowType.DownArrow if self._expanded else QtCore.Qt.ArrowType.RightArrow
        )
        self.toggle_button.setText(title)
        self.toggle_button.toggled.connect(self.set_expanded)
        header_row.addWidget(self.toggle_button, 0)

        if badge:
            badge_label = QtWidgets.QLabel(badge, self)
            badge_label.setObjectName("sectionBadge")
            header_row.addWidget(badge_label, 0)

        if description:
            header_row.addWidget(InfoButton(description, self), 0)

        header_row.addStretch(1)
        root.addLayout(header_row)

        self.content = QtWidgets.QWidget(self)
        self.content_layout = QtWidgets.QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(12, 2, 0, 0)
        self.content_layout.setSpacing(6)
        self.content.setVisible(self._expanded)
        root.addWidget(self.content)

    def set_expanded(self, expanded: bool) -> None:
        self._expanded = bool(expanded)
        self.toggle_button.blockSignals(True)
        self.toggle_button.setChecked(self._expanded)
        self.toggle_button.blockSignals(False)
        self.toggle_button.setArrowType(
            QtCore.Qt.ArrowType.DownArrow if self._expanded else QtCore.Qt.ArrowType.RightArrow
        )
        self.content.setVisible(self._expanded)

    def is_expanded(self) -> bool:
        return bool(self._expanded)


class DockTitleBar(QtWidgets.QWidget):
    collapseRequested = QtCore.Signal()
    redockRequested = QtCore.Signal()

    def __init__(
        self,
        title: str,
        *,
        collapse_tip: str = "",
        redock_tip: str = "",
        show_controls: bool = True,
        parent=None,
    ):
        super().__init__(parent)
        root = QtWidgets.QHBoxLayout(self)
        root.setContentsMargins(8, 4, 8, 4)
        root.setSpacing(6)

        self.title_label = QtWidgets.QLabel(title, self)
        self.title_label.setObjectName("dockTitleLabel")
        root.addWidget(self.title_label, 1)

        self.collapse_button: QtWidgets.QToolButton | None = None
        self.redock_button: QtWidgets.QToolButton | None = None
        if show_controls:
            self.collapse_button = QtWidgets.QToolButton(self)
            self.collapse_button.setObjectName("dockTitleButton")
            self.collapse_button.setText("Collapse")
            self.collapse_button.setToolTip(collapse_tip)
            self.collapse_button.clicked.connect(self.collapseRequested.emit)
            root.addWidget(self.collapse_button, 0)

            self.redock_button = QtWidgets.QToolButton(self)
            self.redock_button.setObjectName("dockTitleButton")
            self.redock_button.setText("Pin Back")
            self.redock_button.setToolTip(redock_tip)
            self.redock_button.clicked.connect(self.redockRequested.emit)
            root.addWidget(self.redock_button, 0)

    def set_title(self, title: str) -> None:
        self.title_label.setText(title)

    def set_collapsed(self, collapsed: bool) -> None:
        if self.collapse_button is not None:
            self.collapse_button.setText("Expand" if collapsed else "Collapse")
