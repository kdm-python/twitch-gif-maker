"""Export controls row and settings widgets."""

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
    """Compact export controls for render timing and target settings."""

    COMPACT_WIDTH_THRESHOLD = 1100

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._compact_mode = False

        self.primary_layout = QHBoxLayout()
        self.primary_layout.setContentsMargins(0, 0, 0, 0)
        self.primary_layout.setSpacing(12)
        self.primary_layout.setAlignment(Qt.AlignVCenter)

        self.secondary_layout = QHBoxLayout()
        self.secondary_layout.setContentsMargins(0, 0, 0, 0)
        self.secondary_layout.setSpacing(12)
        self.secondary_layout.setAlignment(Qt.AlignVCenter)

        self.root_layout = QVBoxLayout(self)
        self.root_layout.setContentsMargins(0, 0, 0, 0)
        self.root_layout.setSpacing(10)

        controls = ExportControlWidgets()
        for group in controls.groups:
            for name, widget in vars(group).items():
                setattr(self, name, widget)

        self.primary_row = QWidget(self)
        self.primary_row.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.primary_row.setLayout(self.primary_layout)
        self.button_row = QWidget(self)
        self.button_row.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.button_row.setLayout(self.secondary_layout)

        self.primary_layout.addWidget(self.gif_preview_play_pause_button)
        self.primary_layout.addWidget(QLabel("Output speed"))
        self.primary_layout.addWidget(self.output_speed_slider)
        self.primary_layout.addWidget(self.output_speed_value_label)
        fps_label = QLabel("FPS")
        self.primary_layout.addWidget(fps_label)
        self.primary_layout.addWidget(self.output_fps_combo)
        self.primary_layout.addSpacing(8)
        self.primary_layout.addWidget(QLabel("Format"))
        self.primary_layout.addWidget(self.export_format_combo)
        self.primary_layout.addStretch(1)

        size_label = QLabel("Size")
        size_separator = QLabel("×")
        sharpness_label = QLabel("Sharpness")
        self.format_control_groups = {
            "fps": (fps_label, self.output_fps_combo),
            "size": (size_label, self.export_width_input, size_separator,
                     self.export_height_input, self.aspect_ratio_lock, self.original_size_button),
            "quality": (self.quality_label, self.quality_preset_combo),
            "sharpness": (sharpness_label, self.sharpness_combo),
            "crop": (self.apply_crop_button, self.reset_crop_button),
        }
        self.audio_volume = QSpinBox()
        self.audio_volume.setRange(0, 200)
        self.audio_volume.setValue(100)
        self.audio_volume.setSuffix("%")
        self.audio_volume.setToolTip("Audio gain. Values above 100% may clip loud recordings.")
        self.audio_fade = QCheckBox("Fade edges")
        self.audio_fade.setToolTip("Short fade in and out to soften abrupt cuts")
        volume_label = QLabel("Volume")
        self.format_control_groups["audio"] = (volume_label, self.audio_volume, self.audio_fade)
        self.secondary_layout.addWidget(volume_label)
        self.secondary_layout.addWidget(self.audio_volume)
        self.secondary_layout.addWidget(self.audio_fade)
        self.secondary_layout.addWidget(size_label)
        self.secondary_layout.addWidget(self.export_width_input)
        self.secondary_layout.addWidget(size_separator)
        self.secondary_layout.addWidget(self.export_height_input)
        self.secondary_layout.addWidget(self.aspect_ratio_lock)
        self.secondary_layout.addWidget(self.original_size_button)
        self.secondary_layout.addWidget(self.quality_label)
        self.secondary_layout.addWidget(self.quality_preset_combo)
        self.secondary_layout.addWidget(sharpness_label)
        self.secondary_layout.addWidget(self.sharpness_combo)
        self.secondary_layout.addStretch(1)
        self.secondary_layout.addWidget(self.generate_preview_button)
        self.secondary_layout.addWidget(self.apply_crop_button)
        self.secondary_layout.addWidget(self.reset_crop_button)

        preset_row = QHBoxLayout()
        preset_row.addWidget(QLabel("Discord preset"))
        self.discord_preset_combo = QComboBox()
        self.discord_preset_combo.addItem("Custom", "")
        for preset in PRESETS.values():
            self.discord_preset_combo.addItem(preset.label, preset.key)
        self.discord_apply_button = QPushButton("Apply preset")
        self.discord_apply_button.setToolTip("Reapply defaults. Square presets centre-crop the current source region; trim and speed are preserved.")
        preset_row.addWidget(self.discord_preset_combo)
        preset_row.addWidget(self.discord_apply_button)
        preset_row.addStretch(1)
        self.discord_feedback = QLabel("Custom settings · no Discord target validation")
        self.discord_feedback.setWordWrap(True)
        self.discord_feedback.setMinimumWidth(0)
        self.root_layout.addLayout(preset_row)
        self.root_layout.addWidget(self.discord_feedback)
        self.root_layout.addWidget(self.primary_row)
        self.root_layout.addWidget(self.button_row)
        self.overflow_row = QWidget(self)
        self.overflow_layout = QHBoxLayout(self.overflow_row)
        self.overflow_layout.setContentsMargins(0, 0, 0, 0)
        self.overflow_layout.setSpacing(12)
        self.overflow_layout.addStretch(1)
        self.root_layout.addWidget(self.overflow_row)
        self._overflow_widgets = (self.quality_label, self.quality_preset_combo,
                                  sharpness_label, self.sharpness_combo,
                                  self.generate_preview_button, self.apply_crop_button,
                                  self.reset_crop_button)
        self._compact_mode = False
        self._apply_layout_mode()
        self.set_output_format(self.export_format_combo.currentText())

    def resize(self, *args, **kwargs):
        result = super().resize(*args, **kwargs)
        self._apply_layout_mode(
            self.parentWidget().width() if self.parentWidget() else self.width()
        )
        return result

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._apply_layout_mode(
            self.parentWidget().width() if self.parentWidget() else self.width()
        )

    def _apply_layout_mode(self, width: int | None = None) -> None:
        target_width = self.width() if width is None else width
        if (
            width is None
            and self.parentWidget() is not None
            and self.parentWidget().width() > 0
        ):
            target_width = self.parentWidget().width()

        compact = target_width < self.COMPACT_WIDTH_THRESHOLD
        if compact != self._compact_mode:
            destination = self.overflow_layout if compact else self.secondary_layout
            for index, widget in enumerate(self._overflow_widgets):
                if compact:
                    destination.insertWidget(index, widget)
                else:
                    destination.addWidget(widget)
            self._compact_mode = compact
            self.set_output_format(self.export_format_combo.currentText())
        self.overflow_row.setVisible(compact)
        self.button_row.setVisible(True)
        self.root_layout.invalidate()

    def bind_window(self, window) -> None:
        """Wire this panel to the main-window controller."""
        self.discord_preset_combo.currentIndexChanged.connect(window.render_controller.discord.apply)
        self.discord_apply_button.clicked.connect(window.render_controller.discord.apply)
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

    def set_preview_playing(self, playing: bool, *, enabled: bool | None = None) -> None:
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
