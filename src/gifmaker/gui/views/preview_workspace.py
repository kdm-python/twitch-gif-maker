"""Resizable preview workspace with one sidebar at compact window sizes."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)


class PreviewWorkspace(QWidget):
    WIDE_WIDTH = 1280

    def __init__(self, source, output, settings, parent=None):
        super().__init__(parent)
        self.compact = None
        self.active_panel = None
        self._view_mode = None
        self._wide_sizes = [290, 720, 310]
        self._visible = {"source": True, "settings": True}
        self.buttons = {}
        self.panels = {}
        self.output = output
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(4)
        bar = QHBoxLayout()
        for name, title in (("source", "Source"), ("settings", "Settings")):
            button = QPushButton(title)
            button.setCheckable(True)
            button.setToolTip(f"Show or hide {title.lower()} panel")
            button.clicked.connect(lambda checked, key=name: self.toggle_panel(key))
            self.buttons[name] = button
            bar.addWidget(button)
        bar.addStretch()
        root.addLayout(bar)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        root.addWidget(self.splitter, 1)
        # Source scales its video to fit while its transport stays pinned.
        source.setMinimumWidth(280)
        self.panels["source"] = source
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setMinimumWidth(280)
        scroll.setWidget(settings)
        self.panels["settings"] = scroll
        output.setMinimumWidth(240)
        self.splitter.addWidget(self.panels["source"])
        self.splitter.addWidget(output)
        self.splitter.addWidget(self.panels["settings"])
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setStretchFactor(2, 0)
        self.drawer = QFrame(self)
        self.drawer.setObjectName("workspace_drawer")
        self.drawer.setAutoFillBackground(True)
        self.drawer.setFrameShape(QFrame.Shape.StyledPanel)
        drawer_layout = QVBoxLayout(self.drawer)
        drawer_layout.setContentsMargins(8, 8, 8, 8)
        heading = QHBoxLayout()
        self.drawer_title = QLabel()
        heading.addWidget(self.drawer_title)
        heading.addStretch()
        close = QPushButton("Close")
        close.clicked.connect(self.close_drawer)
        heading.addWidget(close)
        drawer_layout.addLayout(heading)
        self.drawer.hide()
        self.close_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), self.drawer)
        self.close_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.close_shortcut.activated.connect(self.close_drawer)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._apply_mode()

    def toggle_panel(self, name):
        self._view_mode = None
        self.output.show()
        if self.compact:
            if self.active_panel == name:
                self.close_drawer()
                return
            self.close_drawer()
            self.active_panel = name
            self.drawer_title.setText(name.title())
            self.drawer.layout().addWidget(self.panels[name], 1)
            self.panels[name].show()
            if name == "source":
                self.splitter.insertWidget(0, self.drawer)
            else:
                self.splitter.addWidget(self.drawer)
            self.drawer.show()
            self.buttons[name].setChecked(True)
            self._size_compact_columns()
            close_button = self.drawer.findChild(QPushButton)
            close_button.setFocus()
        else:
            panel = self.panels[name]
            self._visible[name] = panel.isHidden()
            panel.setVisible(self._visible[name])
            self.buttons[name].setChecked(self._visible[name])

    def set_view_mode(self, mode):
        """Give the source, an equal split, or the output the workspace."""
        self._view_mode = mode
        self._apply_view_mode()

    def _apply_view_mode(self):
        mode = self._view_mode
        if mode is None:
            return
        if self.compact:
            if mode == "preview":
                self.close_drawer(preserve_view=True)
            elif self.active_panel != "source":
                self.toggle_panel("source")
                self._view_mode = mode
        else:
            self.panels["source"].setVisible(mode != "preview")
            self.panels["settings"].hide()
            self.buttons["source"].setChecked(mode != "preview")
            self.buttons["settings"].setChecked(False)
        self.output.setVisible(mode != "source")
        if mode == "split":
            available = self.splitter.width() - self.splitter.handleWidth()
            half = available // 2
            if self.compact:
                self.splitter.setSizes([half, available - half])
            else:
                self.splitter.setSizes([half, available - half, 0])

    def close_drawer(self, *, preserve_view=False):
        if not preserve_view:
            self._view_mode = None
            self.output.show()
        if self.active_panel:
            panel = self.panels[self.active_panel]
            panel.hide()
            self.drawer.layout().removeWidget(panel)
            panel.setParent(self)
            self.buttons[self.active_panel].setChecked(False)
            self.buttons[self.active_panel].setFocus()
        self.active_panel = None
        self.drawer.hide()
        self.drawer.setParent(self)

    def _size_compact_columns(self):
        if not self.active_panel:
            return
        available = self.splitter.width() - self.splitter.handleWidth()
        panel_width = min(360, max(280, int(available * 0.32)))
        preview_width = max(240, available - panel_width)
        if self.active_panel == "source":
            self.splitter.setSizes([panel_width, preview_width])
        else:
            self.splitter.setSizes([preview_width, panel_width])

    def _apply_mode(self):
        # Hysteresis prevents repeated reparenting near the breakpoint.
        threshold = self.WIDE_WIDTH + (40 if self.compact else 0)
        compact = self.width() < threshold
        if compact == self.compact:
            return
        if compact:
            if self.compact is False and self._view_mode is None:
                self._wide_sizes = self.splitter.sizes()
            for name, panel in self.panels.items():
                panel.hide()
                panel.setParent(self)
                self.buttons[name].setChecked(False)
        else:
            self.close_drawer(preserve_view=True)
            self.splitter.insertWidget(0, self.panels["source"])
            self.splitter.addWidget(self.panels["settings"])
            for name, panel in self.panels.items():
                panel.setVisible(self._visible[name])
                self.buttons[name].setChecked(self._visible[name])
            self.splitter.setSizes(self._wide_sizes)
        self.compact = compact
        self._apply_view_mode()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_mode()
        # QSplitter preserves the chosen widths. Layout/status updates can also
        # resize this widget; reapplying defaults here would undo the user's split.
