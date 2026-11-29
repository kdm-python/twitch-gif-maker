"""Apply Discord defaults and explain compatibility without hiding manual edits."""
from PySide6.QtCore import QSignalBlocker

from gifmaker.models.discord_presets import PRESETS, artifact_issues, settings_issues


class DiscordPresetController:
    def __init__(self, window):
        self.window = window
        self._measured = None

    def apply(self, *_args):
        w = self.window
        panel = w.export_controls_panel
        key = panel.discord_preset_combo.currentData()
        preset = PRESETS.get(key)
        if preset is None:
            w.render_controller.on_render_setting_changed()
            return
        if w.current_video_path is None:
            panel.discord_preset_combo.setCurrentIndex(0)
            w.export_status_label.setText("Status: Load a source before applying a Discord preset.")
            return
        if key == "soundboard" and w.video_session_controller._animation_source is not None:
            panel.discord_preset_combo.setCurrentIndex(0)
            w.export_status_label.setText("Status: Soundboard needs an MP4 with audio.")
            return
        widgets = (panel.export_format_combo, panel.export_width_input, panel.export_height_input,
                   panel.aspect_ratio_lock, panel.output_fps_combo, panel.sharpness_combo,
                   panel.audio_fade)
        blockers = [QSignalBlocker(widget) for widget in widgets]
        panel.export_format_combo.setCurrentText(preset.output_format)
        if preset.output_format == "MP3":
            panel.audio_fade.setChecked(True)
        else:
            info = w._current_video_info
            if info is not None:
                x, y, width, height = w._current_crop or (0, 0, info.width, info.height)
                if preset.square_size:
                    side = min(width, height)
                    w._current_crop = (x + (width - side) // 2, y + (height - side) // 2, side, side)
                    width = height = preset.square_size
                else:
                    factor = min(1, 640 / max(width, height))
                    width, height = max(1, round(width * factor)), max(1, round(height * factor))
                panel.export_width_input.setValue(width)
                panel.export_height_input.setValue(height)
            panel.aspect_ratio_lock.setChecked(True)
            panel.output_fps_combo.setCurrentIndex(panel.output_fps_combo.findData(preset.fps))
            panel.sharpness_combo.setCurrentIndex(panel.sharpness_combo.findData("off"))
        del blockers
        w.render_controller.on_output_format_changed()

    def update(self):
        w = self.window
        panel = w.export_controls_panel
        preset = PRESETS.get(panel.discord_preset_combo.currentData())
        if preset is None:
            panel.discord_feedback.setText("Custom settings · no Discord target validation")
            return
        try:
            spec = w.render_controller._resolve_render_spec()
            issues = settings_issues(spec)
            measured = w.render_controller._preview_matches(spec)
            if measured:
                path = w._preview_temp_file
                identity = (spec, str(path), path.stat().st_mtime_ns, path.stat().st_size)
                if self._measured is None or self._measured[0] != identity:
                    self._measured = (identity, artifact_issues(spec, path))
                issues = self._measured[1]
            status = ("Needs attention: " + "; ".join(issues) if issues else
                      "Ready · rendered file meets target" if measured else
                      "Generate preview to check actual file size and duration")
        except (OSError, ValueError, RuntimeError) as exc:
            status = str(exc)
        panel.discord_feedback.setText(preset.description + "\n" + status)

    @staticmethod
    def validate_export(spec, path=None):
        try:
            issues = settings_issues(spec) if path is None else artifact_issues(spec, path)
        except Exception as exc:
            raise ValueError(f"Could not verify Discord target: {exc}") from exc
        if issues:
            raise ValueError("Discord target: " + "; ".join(issues) + ". Adjust settings or choose Custom.")
