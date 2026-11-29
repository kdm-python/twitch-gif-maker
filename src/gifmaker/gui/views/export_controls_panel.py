"""Vertical export inspector shared by the sidebar and compact drawer."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from gifmaker.gui.views.export_control_widgets import ExportControlWidgets
from gifmaker.models.discord_presets import PRESETS
from gifmaker.models.render_settings import OutputControlValues
from gifmaker.services.output_formats import get_output_format


class ExportControlsPanel(QWidget):
    """Export controls for render timing and target settings."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(260)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.root_layout = QVBoxLayout(self)
        self.root_layout.setContentsMargins(8, 8, 8, 8)
        self.root_layout.setSpacing(12)
        controls = ExportControlWidgets()
        for group in controls.groups:
            for name, widget in vars(group).items():
                setattr(self, name, widget)

        self._rows = []

        def row(*widgets):
            container = QWidget()
            layout = QHBoxLayout(container)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(6)
            for widget in widgets:
                layout.addWidget(widget)
            layout.addStretch()
            self.root_layout.addWidget(container)
            self._rows.append((container, widgets))
            return layout

        def heading(text):
            label = QLabel(text)
            font = label.font()
            font.setBold(True)
            label.setFont(font)
            self.root_layout.addWidget(label)
            return label

        heading("Export settings")
        self.discord_preset_combo = QComboBox()
        self.discord_preset_combo.addItem("Custom", "")
        for preset in PRESETS.values():
            self.discord_preset_combo.addItem(preset.label, preset.key)
        self.discord_preset_combo.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.root_layout.addWidget(QLabel("Discord preset"))
        self.root_layout.addWidget(self.discord_preset_combo)
        self.discord_apply_button = QPushButton("Apply preset")
        self.discord_apply_button.setToolTip(
            "Reapply defaults. Square presets centre-crop the current source region; trim and speed are preserved."
        )
        self.root_layout.addWidget(self.discord_apply_button)
        self.discord_feedback = QLabel("Custom settings · no Discord target validation")
        self.discord_feedback.setWordWrap(True)
        self.discord_feedback.setMinimumWidth(0)
        self.root_layout.addWidget(self.discord_feedback)
        row(QLabel("Format"), self.export_format_combo)
        heading("Timing")
        self.root_layout.addWidget(QLabel("Output speed"))
        self.output_speed_slider.setMinimumWidth(60)
        self.output_speed_slider.setMaximumWidth(16777215)
        row(self.output_speed_slider, self.output_speed_value_label)
        fps_label = QLabel("FPS")
        row(fps_label, self.output_fps_combo)
        self.image_heading = heading("Image")
        size_label = QLabel("Size")
        self.root_layout.addWidget(size_label)
        size_separator = QLabel("×")
        row(self.export_width_input, size_separator, self.export_height_input)
        row(self.aspect_ratio_lock, self.original_size_button)
        row(self.quality_label, self.quality_preset_combo)
        sharpness_label = QLabel("Sharpness")
        row(sharpness_label, self.sharpness_combo)
        row(self.apply_crop_button, self.reset_crop_button)
        self.audio_volume = QSpinBox()
        self.audio_volume.setRange(0, 200)
        self.audio_volume.setValue(100)
        self.audio_volume.setSuffix("%")
        self.audio_volume.setToolTip(
            "Audio gain. Values above 100% may clip loud recordings."
        )
        self.audio_fade = QCheckBox("Fade edges")
        volume_label = QLabel("Volume")
        row(volume_label, self.audio_volume)
        self.root_layout.addWidget(self.audio_fade)
        self.format_control_groups = {
            "fps": (fps_label, self.output_fps_combo),
            "size": (
                size_label,
                self.export_width_input,
                size_separator,
                self.export_height_input,
                self.aspect_ratio_lock,
                self.original_size_button,
            ),
            "quality": (self.quality_label, self.quality_preset_combo),
            "sharpness": (sharpness_label, self.sharpness_combo),
            "crop": (self.apply_crop_button, self.reset_crop_button),
            "audio": (volume_label, self.audio_volume, self.audio_fade),
        }
        # These actions are composed into the main toolbar by MainWindow.
        self.root_layout.addStretch(1)
        self.set_output_format(self.export_format_combo.currentText())

    def bind_window(self, window) -> None:
        """Wire this panel to the main-window controller."""
        self.discord_preset_combo.currentIndexChanged.connect(
            window.render_controller.discord.apply
        )
        self.discord_apply_button.clicked.connect(
            window.render_controller.discord.apply
        )
        self.audio_volume.valueChanged.connect(window.on_render_setting_changed)
        self.audio_fade.toggled.connect(window.on_render_setting_changed)
        self.output_speed_slider.valueChanged.connect(window.on_output_speed_changed)
        self.export_width_input.valueChanged.connect(window.on_width_changed)
        self.export_height_input.valueChanged.connect(window.on_height_changed)
        self.aspect_ratio_lock.toggled.connect(window.on_render_setting_changed)
        self.original_size_button.clicked.connect(window.use_original_size)
        self.output_fps_combo.currentIndexChanged.connect(
            window.on_render_setting_changed
        )
        self.export_format_combo.currentIndexChanged.connect(
            window.on_output_format_changed
        )
        self.quality_preset_combo.currentIndexChanged.connect(
            window.on_render_setting_changed
        )
        self.sharpness_combo.currentIndexChanged.connect(
            window.on_render_setting_changed
        )
        self.generate_preview_button.clicked.connect(window.generate_gif_preview)
        self.apply_crop_button.clicked.connect(window.apply_crop_to_preview)
        self.reset_crop_button.clicked.connect(window.reset_preview_crop)
        self.gif_preview_play_pause_button.clicked.connect(
            window.set_gif_preview_playing
        )

    def set_preview_playing(
        self, playing: bool, *, enabled: bool | None = None
    ) -> None:
        """Synchronise the compact preview control with the player lifecycle."""
        button = self.gif_preview_play_pause_button
        button.setChecked(playing)
        icon = (
            QStyle.StandardPixmap.SP_MediaPause
            if playing
            else QStyle.StandardPixmap.SP_MediaPlay
        )
        action = "Pause" if playing else "Play"
        icon_size = QSize(16, 16)
        glyph = button.style().standardIcon(icon).pixmap(icon_size)
        tinted_glyph = QPixmap(icon_size)
        tinted_glyph.fill(Qt.GlobalColor.transparent)
        painter = QPainter(tinted_glyph)
        painter.drawPixmap(0, 0, glyph)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(tinted_glyph.rect(), button.palette().buttonText())
        painter.end()
        button.setIcon(QIcon(tinted_glyph))
        button.setIconSize(icon_size)
        button.setToolTip(f"{action} output preview")
        button.setAccessibleName(f"{action} output preview")
        if enabled is not None:
            button.setEnabled(enabled)

    def set_output_format(self, output_format: str) -> None:
        """Show the selected format's optional control groups."""
        groups = get_output_format(output_format).control_groups
        for name, widgets in self.format_control_groups.items():
            for widget in widgets:
                widget.setVisible(name in groups)
        self.image_heading.setVisible("size" in groups)
        for container, widgets in self._rows:
            container.setVisible(any(not widget.isHidden() for widget in widgets))

    def control_values(self) -> OutputControlValues:
        """Capture control values without exposing widgets to render resolution."""
        return OutputControlValues(
            playback_speed=self.output_speed_slider.value() / 100,
            fps=int(self.output_fps_combo.currentData() or 24),
            width=self.export_width_input.value(),
            height=self.export_height_input.value(),
            quality_preset=str(self.quality_preset_combo.currentData()),
            sharpness_preset=str(self.sharpness_combo.currentData()),
        )
