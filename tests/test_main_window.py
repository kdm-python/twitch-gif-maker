import os
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QProcess, QRect, QSettings, Qt, QUrl
from PySide6.QtGui import QFont, QImage, QKeySequence, QResizeEvent
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QGroupBox,
    QLabel,
    QMessageBox,
    QSplitter,
    QTextBrowser,
)

from gifmaker.controllers.render_controller import _RenderProcessJob
from gifmaker.gui.main_window import MainWindow
from gifmaker.gui.shortcut_manager import ShortcutManager
from gifmaker.models.render_settings import (
    RenderSettings,
    RenderSpec,
    format_ms,
    parse_time_input,
)


def test_main_window_uses_horizontal_splitter_for_adjustable_side_panels() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.resize(1440, 900)
    window.show()
    app.processEvents()
    splitter = window.preview_splitter
    assert isinstance(splitter, QSplitter)
    assert splitter.orientation() == Qt.Horizontal
    assert splitter.count() == 3
    assert splitter.widget(0) is window.preview_panel
    assert splitter.widget(1).isAncestorOf(window.gif_preview_label)
    assert splitter.widget(2).isAncestorOf(window.export_controls_panel)
    assert splitter.sizes()[1] > splitter.sizes()[0]
    splitter.setSizes([330, 700, 350])
    app.processEvents()
    assert splitter.sizes()[0] >= 330
    window.close()


def test_main_window_allows_tighter_horizontal_minimum() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    assert window.minimumWidth() <= 640
    assert window.minimumHeight() == 500
    window.close()
    app.processEvents()


def test_startup_opens_all_panels_when_screen_is_large_enough() -> None:
    app = QApplication.instance() or QApplication([])
    screen = Mock()
    screen.availableGeometry.return_value = QRect(0, 0, 1600, 1000)
    with patch.object(MainWindow, "screen", return_value=screen):
        window = MainWindow()
    window.show()
    app.processEvents()
    try:
        assert window.width() == 1344
        assert not window.workspace.compact
        assert window.preview_panel.isVisible()
        assert window.export_controls_panel.isVisible()
        assert window.gif_preview_label.isVisible()
    finally:
        window.close()


def test_workspace_view_shortcuts_in_wide_and_compact_layouts() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.show()
    try:
        for width in (1440, 960):
            window.resize(width, 800)
            app.processEvents()
            for name, key in (("source_full", "Shift+H"),
                              ("equal_split", "Shift+J"),
                              ("preview_full", "Shift+K")):
                shortcut = window.shortcut_manager.shortcuts[name]
                assert shortcut.key() == QKeySequence(key)
                assert not shortcut.autoRepeat()
                shortcut.activated.emit()
                app.processEvents()
                assert not window.export_controls_panel.isVisible()
                assert window.preview_panel.isVisible() == (name != "preview_full")
                assert window.gif_preview_label.isVisible() == (name != "source_full")
                if name == "equal_split":
                    sizes = window.preview_splitter.sizes()
                    assert abs(sizes[0] - sizes[1]) <= 1
            window.shortcut_manager.shortcuts["toggle_source_panel"].activated.emit()
            app.processEvents()
            assert window.preview_panel.isVisible()
            assert window.gif_preview_label.isVisible()
            window.shortcut_manager.shortcuts["toggle_settings_panel"].activated.emit()
            app.processEvents()
            assert window.export_controls_panel.isVisible()
            assert window.gif_preview_label.isVisible()
    finally:
        window.close()


def test_compact_custom_split_survives_live_update_layout_events() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.resize(960, 800)
    window.show()
    app.processEvents()
    window.workspace.toggle_panel("source")
    app.processEvents()
    window.preview_splitter.setSizes([470, 470])
    sizes = window.preview_splitter.sizes()
    try:
        window.current_video_path = str(Path(__file__).parent / "fixtures/small_floor_landscape.mp4")
        window.total_frames = 241
        window.current_video_fps = 24
        window.seek_slider.setRange(0, 240)
        window.seek_slider.set_total_frames(241)
        window.seek_slider.set_selection(0, 240)
        window._last_preview_spec = window.render_controller._resolve_render_spec()
        window.preview_controller.load(Path(__file__).parent / "fixtures/luddy.webp")
        window.preview_controller.pause()
        for callback, position in ((window._shortcut_start_set, 1500),
                                   (window._shortcut_end_set, 6000)):
            with patch.object(window.media_player, "source", return_value=QUrl.fromLocalFile(window.current_video_path)), patch.object(
                window.media_player, "position", return_value=position
            ):
                callback()
            assert window.render_controller._preview_debounce.isActive()
            window.render_controller._preview_debounce.stop()
            app.processEvents()
            assert window.preview_splitter.sizes() == sizes
        for text in ("Status: Updating preview...", "Status: Generating preview...",
                     "Status: Preview ready. Click Export to save."):
            window.export_status_label.setText(text)
            # Status/layout updates can deliver a workspace resize event even
            # while its width is unchanged (for example when height changes).
            window.workspace.resizeEvent(QResizeEvent(
                window.workspace.size(), window.workspace.size()
            ))
            app.processEvents()
            assert window.preview_splitter.sizes() == sizes
    finally:
        window.close()


def test_compact_sidebar_sits_beside_and_resizes_the_complete_preview() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.resize(760, 540)
    window.show()
    app.processEvents()
    canvas = window.gif_preview_label.size()
    assert canvas.width() > 680
    assert canvas.height() > 340
    for name in ("source", "settings"):
        window.workspace.buttons[name].click()
        app.processEvents()
        assert window.workspace.active_panel == name
        assert window.workspace.drawer.isVisible()
        assert window.preview_splitter.count() == 2
        assert window.gif_preview_label.width() < canvas.width()
        assert window.gif_preview_label.height() == canvas.height()
        drawer_rect = window.workspace.drawer.rect()
        drawer_rect.moveTopLeft(
            window.workspace.drawer.mapTo(window.workspace, drawer_rect.topLeft())
        )
        preview_rect = window.gif_preview_label.rect()
        preview_rect.moveTopLeft(
            window.gif_preview_label.mapTo(window.workspace, preview_rect.topLeft())
        )
        assert not drawer_rect.intersects(preview_rect)
        assert window.workspace.drawer.width() < window.workspace.width() // 2
        window.workspace.close_drawer()
    window.workspace.close_drawer()
    assert window.workspace.active_panel is None
    assert window.gif_preview_label.size() == canvas
    window.close()


def test_workspace_shortcuts_toggle_source_and_settings_like_their_buttons() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.resize(760, 540)
    window.show()
    app.processEvents()

    source = window.shortcut_manager.shortcuts["toggle_source_panel"]
    settings = window.shortcut_manager.shortcuts["toggle_settings_panel"]

    source.activated.emit()
    app.processEvents()
    assert window.workspace.active_panel == "source"
    assert window.workspace.buttons["source"].isChecked()

    source.activated.emit()
    app.processEvents()
    assert window.workspace.active_panel is None

    settings.activated.emit()
    app.processEvents()
    assert window.workspace.active_panel == "settings"
    assert window.workspace.buttons["settings"].isChecked()

    source.activated.emit()
    app.processEvents()
    assert window.workspace.active_panel == "source"
    assert not window.workspace.buttons["settings"].isChecked()
    window.close()


def test_dropped_non_mp4_shows_an_explanatory_dialog(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    unsupported = tmp_path / "clip.mov"
    unsupported.write_bytes(b"video")

    with patch.object(QMessageBox, "warning") as warning:
        window.open_dropped_video(str(unsupported))

    warning.assert_called_once()
    assert warning.call_args.args[1] == "Unsupported video"
    assert "MP4 and animated WebP" in warning.call_args.args[2]
    app.quit()


def test_dropped_mp4_uses_the_existing_video_loading_path(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    source = tmp_path / "clip.MP4"
    source.write_bytes(b"video")
    video_info = object()

    with (
        patch(
            "gifmaker.controllers.video_session_controller.probe_video",
            return_value=video_info,
        ),
        patch.object(
            window.video_session_controller, "load_video_preview"
        ) as load_preview,
    ):
        window.open_dropped_video(str(source))

    assert window.current_video_path == str(source)
    load_preview.assert_called_once_with(str(source), video_info, None)
    app.quit()


def test_seek_slider_moves_media_player_to_frame_position_in_milliseconds() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.current_video_fps = 2.0
    window.total_frames = 10
    window.seek_slider.setRange(0, 9)
    window.seek_slider.set_total_frames(10)
    window.seek_slider.setValue(4)

    with patch.object(window.media_player, "setPosition") as set_position:
        window.on_seek_slider_pressed()
        window.on_seek_slider_moved(4)
        window.on_seek_slider_released()

    assert set_position.call_args_list[-1].args[0] == 2000

    app.quit()


def test_export_format_combo_defaults_to_webp_with_gif_available() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()

    combo = window.export_format_combo
    assert isinstance(combo, QComboBox)
    assert combo.count() == 3
    assert combo.itemText(0) == "WebP"
    assert combo.itemText(1) == "GIF"
    assert combo.itemText(2) == "MP3"
    assert combo.currentText() == "WebP"

    app.quit()


def test_reset_preview_crop_clears_box_and_window_state() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window._current_crop = (10, 20, 30, 40)
    window.gif_preview_label._crop_label_rect = (
        window.gif_preview_label._crop_label_rect
        or window.gif_preview_label._crop_label_rect
    )
    window.gif_preview_label._crop_label_rect = (
        window.gif_preview_label._crop_label_rect
    )
    window.gif_preview_label._crop_mode = "moving"

    window.reset_preview_crop()

    assert window._current_crop is None
    assert window.gif_preview_label._crop_label_rect is None
    assert window.gif_preview_label._crop_mode == "idle"

    app.quit()


def test_reset_preview_crop_restores_source_aspect_for_preview_and_export(
    tmp_path: Path,
) -> None:
    """Reset must not reuse square/tall output dimensions from an applied crop."""
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    source = tmp_path / "input.mp4"
    source.write_bytes(b"video")
    window.current_video_path = str(source)
    window.clip_start_time = 0.0
    window.clip_end_time = 1.0
    window._current_video_info = type("Video", (), {"width": 1920, "height": 1080})()
    window._current_crop = (100, 100, 800, 800)
    window.export_width_input.setValue(640)
    window.export_height_input.setValue(640)
    window.gif_preview_label.set_video_size(1920, 1080)
    window.gif_preview_label.set_coordinate_space(window._current_crop)

    with (
        patch.object(
            window.render_controller.render_service, "build_command"
        ) as build_mock,
        patch.object(window.render_controller, "_start_process"),
    ):
        window.reset_preview_crop()

    assert window._current_crop is None
    assert window.gif_preview_label._coordinate_space == (0, 0, 1920, 1080)
    assert window.export_width_input.value() == 640
    assert window.export_height_input.value() == 360
    assert build_mock.call_args.args[0].settings.crop is None
    assert build_mock.call_args.args[0].settings.height == 360
    app.quit()


def test_shortcut_manager_registers_expected_key_bindings() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    manager = ShortcutManager(window)

    assert manager.shortcuts["left"].key() == QKeySequence(Qt.Key.Key_Left)
    assert manager.shortcuts["right"].key() == QKeySequence(Qt.Key.Key_Right)
    assert manager.shortcuts["play_pause"].key() == QKeySequence(Qt.Key.Key_Space)
    assert manager.shortcuts["toggle_mute"].key() == QKeySequence(Qt.Key.Key_M)
    assert manager.shortcuts["speed_down"].key() == QKeySequence(Qt.Key.Key_Comma)
    assert manager.shortcuts["speed_up"].key() == QKeySequence(Qt.Key.Key_Period)
    assert manager.shortcuts["start_set"].key() == QKeySequence(Qt.Key.Key_C)
    assert manager.shortcuts["start_left"].key() == QKeySequence(Qt.Key.Key_Z)
    assert manager.shortcuts["start_right"].key() == QKeySequence(Qt.Key.Key_X)
    assert manager.shortcuts["end_set"].key() == QKeySequence(Qt.Key.Key_V)
    assert manager.shortcuts["end_left"].key() == QKeySequence(Qt.Key.Key_B)
    assert manager.shortcuts["end_right"].key() == QKeySequence(Qt.Key.Key_N)
    assert manager.shortcuts["open_file"].key() == QKeySequence("Shift+O")
    assert manager.shortcuts["export_file"].key() == QKeySequence("Shift+E")
    assert manager.shortcuts["toggle_source_panel"].key() == QKeySequence(Qt.Key.Key_I)
    assert manager.shortcuts["toggle_settings_panel"].key() == QKeySequence(Qt.Key.Key_O)
    assert not manager.shortcuts["toggle_source_panel"].autoRepeat()
    assert not manager.shortcuts["toggle_settings_panel"].autoRepeat()
    assert manager.shortcuts["apply_crop"].key() == QKeySequence(Qt.Key.Key_A)
    assert manager.shortcuts["reset_crop"].key() == QKeySequence(Qt.Key.Key_R)
    assert manager.shortcuts["output_speed_down"].key() == QKeySequence(
        Qt.Key.Key_BracketLeft
    )
    assert manager.shortcuts["output_speed_up"].key() == QKeySequence(
        Qt.Key.Key_BracketRight
    )
    assert manager.shortcuts["output_speed_down"].autoRepeat()

    app.quit()


def test_bracket_shortcuts_step_output_speed_slider() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.output_speed_slider.setValue(100)

    window._shortcut_output_speed_down()
    assert window.output_speed_slider.value() == 95

    window._shortcut_output_speed_up()
    assert window.output_speed_slider.value() == 100
    app.quit()


def test_file_menu_contains_shortcuts_action_and_opens_reference_dialog() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()

    assert [action.text() for action in window.file_menu.actions()] == [
        "Shortcuts",
        "Documentation",
        "",
        "Theme",
    ]
    assert [action.text() for action in window.theme_menu.actions()] == [
        "Light",
        "Dark",
    ]
    assert window.theme_actions[window.current_theme].isChecked()
    window.shortcuts_action.trigger()
    dialog = window.shortcuts_dialog
    assert dialog.windowTitle() == "Keyboard Shortcuts"
    assert [group.title() for group in dialog.findChildren(QGroupBox)] == [
        "Video player",
        "Start and end frame controls",
        "File management",
        "Output preview controls",
        "Work mode",
        "Workspace",
    ]
    dialog.close()
    app.quit()


def test_documentation_menu_renders_readme_in_scrollable_dialog() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.documentation_action.trigger()
    dialog = window.documentation_dialog
    browser = dialog.findChild(QTextBrowser, "documentation_browser")

    assert dialog.windowTitle() == "Documentation"
    assert dialog.isVisible()
    assert browser.isReadOnly()
    assert "Preview workflow" in browser.toPlainText()
    assert "<h1" in browser.toHtml()
    assert browser.verticalScrollBar() is not None
    dialog.close()
    app.quit()


def test_documentation_reports_unavailable_readme() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    with patch(
        "gifmaker.gui.main_window.load_documentation",
        side_effect=OSError("unavailable"),
    ):
        dialog = window.show_documentation_dialog()
    assert (
        "Unable to load documentation: unavailable"
        in dialog.findChild(QTextBrowser, "documentation_browser").toPlainText()
    )
    dialog.close()
    app.quit()


def test_documentation_uses_installed_distribution_description(tmp_path: Path) -> None:
    from email.message import Message

    from gifmaker.gui.main_window import load_documentation

    distribution = Message()
    distribution.set_payload("# Installed guide\n\nPreview workflow")
    with (
        patch(
            "gifmaker.gui.main_window.__file__",
            str(tmp_path / "site" / "gifmaker" / "gui" / "main_window.py"),
        ),
        patch("gifmaker.gui.main_window.metadata", return_value=distribution),
    ):
        assert "Installed guide" in load_documentation()


def test_theme_menu_applies_dark_and_restores_saved_choice_on_next_window() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()

    window.theme_actions["dark"].trigger()
    assert window.current_theme == "dark"
    assert window.theme_actions["dark"].isChecked()
    assert "#17191f" in app.styleSheet()

    reopened_window = MainWindow()
    assert reopened_window.current_theme == "dark"
    assert reopened_window.theme_actions["dark"].isChecked()

    reopened_window.theme_actions["light"].trigger()
    assert reopened_window.current_theme == "light"
    assert reopened_window.theme_actions["light"].isChecked()
    assert app.styleSheet() == ""
    settings = QSettings("T10Nat", "GIF Maker")
    assert settings.value(MainWindow._THEME_SETTING_KEY) == "light"
    app.quit()


def test_render_settings_helpers_parse_and_format_time() -> None:
    assert parse_time_input("1:02:03") == 62.03
    assert parse_time_input("00:05:00") == 5.0
    assert parse_time_input("00:00:05") == 0.05
    assert format_ms(12345) == "00:12:34"

    settings = RenderSettings(
        start_seconds=1.5,
        end_seconds=3.0,
        fps=24,
        width=320,
        playback_speed=1.5,
        crop=(10, 20, 30, 40),
    )
    assert settings.start_seconds == 1.5
    assert settings.end_seconds == 3.0
    assert settings.width == 320
    assert settings.playback_speed == 1.5
    assert settings.effective_fps == 24


def test_main_window_has_compact_player_controls_and_inline_selection_length() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()

    assert hasattr(window, "playback_speed_combo")
    assert hasattr(window.preview_panel, "playback_speed_combo")
    assert window.preview_panel.playback_speed_combo.itemText(0) == "0.25×"
    assert window.preview_panel.playback_speed_combo.itemText(1) == "0.5×"
    assert window.preview_panel.playback_speed_combo.itemText(2) == "1×"
    assert window.preview_panel.playback_speed_combo.itemText(3) == "1.5×"
    assert window.preview_panel.playback_speed_combo.itemText(4) == "2×"
    assert not hasattr(window.preview_panel, "selection_group")
    controls = window.preview_panel.controls_layout
    assert controls.itemAtPosition(0, 0).widget() is window.play_button
    assert controls.itemAtPosition(0, 1).widget() is window.playback_speed_combo
    assert controls.itemAtPosition(1, 0).widget() is window.seek_slider
    assert controls.itemAtPosition(3, 0).widget() is window.seek_time_label
    assert controls.itemAtPosition(4, 0).widget() is window.clip_selection_label
    assert controls.itemAtPosition(0, 2).widget() is window.mute_button
    assert window.clip_selection_label.text() == "Length: —"
    assert window.mute_button.text() == ""
    assert window.mute_button.toolTip() == "Mute video audio"
    assert window.open_button.text() == "Open Video File"
    assert window.output_speed_slider.minimum() == 25
    assert window.output_speed_slider.maximum() == 300
    assert window.output_speed_slider.value() == 100
    assert window.output_fps_combo.currentData() == 24
    assert window.aspect_ratio_lock.isChecked()
    assert window.export_format_combo.currentText() == "WebP"
    assert window.quality_preset_combo.currentData() == "balanced"
    assert window.sharpness_combo.currentData() == "mild"
    assert not window.quality_preset_combo.isHidden()

    app.quit()


def test_metadata_lives_with_source_and_footer_can_shrink() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()

    assert not hasattr(window, "video_file_label")
    assert window.preview_panel.isAncestorOf(window.video_meta_label)
    assert window.render_status_frame.isAncestorOf(window.export_status_label)
    assert window.output_summary_label.minimumWidth() == 0

    window.update_video_info(
        "/var/folders/example/temp.mp4",
        duration=3.5,
        width=400,
        height=300,
        fps=24,
        codec="h264",
    )
    assert all(
        "/var/folders" not in label.text()
        for label in window.centralWidget().findChildren(QLabel)
    )
    assert window.video_meta_label.text() == (
        "Duration: 3.50s | Resolution: 400x300 | FPS: 24.00 | Codec: h264"
    )
    app.quit()


def test_application_controls_share_one_global_font() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()

    for widget in (
        window.preview_panel,
        window.play_button,
        window.playback_speed_combo,
        window.output_fps_combo,
        window.export_format_combo,
        window.quality_preset_combo,
        window.sharpness_combo,
        window.export_width_input,
        window.seek_time_label,
        window.output_summary_label,
        window.open_button,
        window.export_button,
    ):
        assert widget.font().family() == window.preview_panel.font().family()
        assert widget.font().weight() == QFont.Weight.Normal

    app.quit()


def test_render_status_shows_activity_indicator_for_preview_generation() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()

    window.export_status_label.setText("Status: Generating preview...")
    assert window.render_activity_indicator._timer.isActive()

    window.export_status_label.setText("Status: Preview ready. Click Export to save.")
    assert not window.render_activity_indicator._timer.isActive()
    app.quit()


def test_quality_control_is_webp_only_and_gif_uses_its_fixed_palette() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.current_video_path = "input.mp4"
    window.clip_start_time = 0.0
    window.clip_end_time = 1.0
    assert window.render_controller._resolve_render_settings().quality_preset == "balanced"
    assert not window.quality_preset_combo.isHidden()

    window.export_format_combo.setCurrentText("GIF")
    assert window.quality_preset_combo.isHidden()
    assert (
        window.render_controller._resolve_render_settings().quality_preset == "balanced"
    )
    app.quit()


def test_format_switch_preserves_shared_controls_and_webp_quality() -> None:
    """Changing format must not reset the existing editing controls."""
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.output_speed_slider.setValue(150)
    window.output_fps_combo.setCurrentIndex(window.output_fps_combo.findData(30))
    window.quality_preset_combo.setCurrentIndex(window.quality_preset_combo.findData("high"))
    window.sharpness_combo.setCurrentIndex(window.sharpness_combo.findData("strong"))
    window.current_video_path = "input.mp4"
    window.clip_start_time = 0.0
    window.clip_end_time = 1.0

    window.export_format_combo.setCurrentText("GIF")
    gif = window.render_controller._resolve_render_settings()
    assert (gif.playback_speed, gif.fps, gif.sharpness_preset, gif.quality_preset) == (
        1.5, 30, "strong", "balanced"
    )
    assert window.quality_preset_combo.isHidden()

    window.export_format_combo.setCurrentText("WebP")
    webp = window.render_controller._resolve_render_settings()
    assert (webp.playback_speed, webp.fps, webp.sharpness_preset, webp.quality_preset) == (
        1.5, 30, "strong", "high"
    )
    assert not window.quality_preset_combo.isHidden()
    window.close()
    app.quit()


def test_preview_playback_remains_available_outside_settings() -> None:
    """The generated preview has one compact play/pause control on the first row."""
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    panel = window.export_controls_panel

    assert not hasattr(panel, "export_start_input")
    assert not hasattr(panel, "export_end_input")
    button = panel.gif_preview_play_pause_button
    assert not panel.isAncestorOf(button)
    assert window.centralWidget().isAncestorOf(button)
    assert button.text() == ""
    assert button.size().width() == button.size().height() == 32

    app.quit()


def test_gif_preview_playback_toggle_uses_p_shortcut() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    shortcut = window.shortcut_manager.shortcuts["toggle_gif_preview_playback"]

    assert shortcut.key() == QKeySequence(Qt.Key.Key_P)
    window.close()
    app.quit()


def test_output_dimensions_remain_linked_to_the_source_aspect_ratio() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window._current_video_info = type("Video", (), {"width": 1920, "height": 1080})()

    window.export_width_input.setValue(800)
    assert window.export_height_input.value() == 450

    window.export_height_input.setValue(900)
    assert window.export_width_input.value() == 1600

    window.use_original_size()
    assert window.export_width_input.value() == 1920
    assert window.export_height_input.value() == 1080
    app.quit()


def test_output_settings_resolve_and_retime_the_generated_preview() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.clip_start_time = 1.0
    window.clip_end_time = 3.0
    window.output_speed_slider.setValue(150)
    window.output_fps_combo.setCurrentIndex(window.output_fps_combo.findData(30))

    settings = window.render_controller._resolve_render_settings()

    assert window.output_speed_value_label.text() == "1.5×"
    assert settings.playback_speed == 1.5
    assert settings.fps == 30

    window._preview_frame_durations = [120]
    window._last_preview_settings = RenderSettings(
        start_seconds=1.0, end_seconds=3.0, playback_speed=1.0
    )
    assert window.preview_controller._frame_delay(0) == 80

    app.quit()


def test_generate_preview_keeps_the_active_crop(tmp_path: Path) -> None:
    """Refreshing a preview must never be a hidden reset-crop action."""
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    source = tmp_path / "input.mp4"
    source.write_bytes(b"video")
    window.current_video_path = str(source)
    window.clip_start_time = 0.0
    window.clip_end_time = 1.0
    window._current_crop = (10, 20, 100, 80)

    with (
        patch.object(
            window.render_controller.render_service, "build_command"
        ) as build_mock,
        patch.object(window.render_controller, "_start_process"),
    ):
        window.render_controller.generate_gif_preview()

    assert window._current_crop == (10, 20, 100, 80)
    assert build_mock.call_args.args[0].settings.crop == (10, 20, 100, 80)
    app.quit()


def test_preview_cache_never_matches_a_different_export_format(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    source = str(tmp_path / "input.mp4")
    preview = tmp_path / "preview.gif"
    preview.write_bytes(b"preview")
    settings = RenderSettings(start_seconds=0.0, end_seconds=1.0)
    window._preview_temp_file = preview
    window._last_preview_spec = RenderSpec(source, "GIF", settings)

    assert not window.render_controller._preview_matches(
        RenderSpec(source, "WebP", settings)
    )
    app.quit()


def test_stale_preview_process_result_is_discarded(tmp_path: Path) -> None:
    """An older FFmpeg job must never replace a newer settings revision."""
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    preview = tmp_path / "stale.gif"
    preview.write_bytes(b"stale")
    source = str(tmp_path / "input.mp4")
    spec = RenderSpec(source, "GIF", RenderSettings(start_seconds=0.0, end_seconds=1.0))
    job = _RenderProcessJob(QProcess(window), spec, preview, revision=1)
    window._render_revision = 2
    window.render_controller._preview_job = job

    window.render_controller._on_preview_finished(job, 0, None)

    assert window.render_controller._preview_job is None
    assert not preview.exists()
    assert window._last_preview_spec is None
    app.quit()


def test_render_change_debounces_a_refresh_when_a_preview_exists(
    tmp_path: Path,
) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    source = str(tmp_path / "input.mp4")
    window.current_video_path = source
    window.clip_start_time = 0.0
    window.clip_end_time = 1.0
    window._last_preview_spec = RenderSpec(
        source, "GIF", RenderSettings(start_seconds=0.0, end_seconds=1.0)
    )

    with patch.object(
        window.render_controller, "_schedule_preview_refresh"
    ) as schedule:
        window.render_controller.on_render_setting_changed()

    schedule.assert_called_once_with()
    app.quit()


def test_locked_preview_defers_edits_and_unlock_renders_latest_settings(
    tmp_path: Path,
) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.current_video_path = str(tmp_path / "input.mp4")
    window.clip_start_time, window.clip_end_time = 0.0, 1.0
    controller = window.render_controller
    window._last_preview_spec = controller._resolve_render_spec()
    window._last_preview_settings = window._last_preview_spec.settings
    window.preview_lock_button.click()

    with (
        patch.object(controller, "_schedule_preview_refresh") as schedule,
        patch.object(controller, "generate_gif_preview") as generate,
    ):
        window.output_speed_slider.setValue(150)
        assert controller.preview_locked
        assert window.preview_controller._preview_speed() == 1.0
        assert "out of date" in window.export_status_label.text()
        schedule.assert_not_called()
        generate.assert_not_called()
        window.preview_lock_button.click()
        generate.assert_called_once_with()
        assert not controller.preview_locked
    app.quit()


def test_locked_generate_and_crop_actions_do_not_unlock(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.current_video_path = str(tmp_path / "input.mp4")
    window.clip_start_time, window.clip_end_time = 0.0, 1.0
    controller = window.render_controller
    window.preview_lock_button.click()
    window._current_crop = (0, 0, 20, 20)
    with patch.object(controller, "generate_gif_preview") as generate:
        controller.apply_crop_to_preview()
        controller.reset_preview_crop()
        generate.assert_not_called()
    with (
        patch.object(controller.render_service, "build_command"),
        patch.object(controller, "_start_process"),
    ):
        controller.generate_gif_preview()
    assert controller.preview_locked
    assert window.preview_lock_button.isChecked()
    app.quit()


def test_preview_lock_cancels_pending_refresh_and_shortcut_does_not_repeat(
    tmp_path: Path,
) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.current_video_path = str(tmp_path / "input.mp4")
    window.clip_start_time, window.clip_end_time = 0.0, 1.0
    controller = window.render_controller
    controller._preview_debounce.start(10000)
    window.preview_lock_button.click()
    assert not controller._preview_debounce.isActive()
    shortcut = window.shortcut_manager.shortcuts["toggle_preview_lock"]
    assert shortcut.key() == QKeySequence(Qt.Key.Key_L)
    assert not shortcut.autoRepeat()
    with patch.object(controller, "generate_gif_preview") as generate:
        shortcut.activated.emit()
        generate.assert_called_once_with()
    app.quit()


def test_unlock_without_first_preview_or_pending_changes_does_not_render(
    tmp_path: Path,
) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.current_video_path = str(tmp_path / "input.mp4")
    window.clip_start_time, window.clip_end_time = 0.0, 1.0
    with patch.object(window.render_controller, "generate_gif_preview") as generate:
        window.preview_lock_button.click()
        window.preview_lock_button.click()
        generate.assert_not_called()
        window._last_preview_spec = window.render_controller._resolve_render_spec()
        window.preview_lock_button.click()
        window.preview_lock_button.click()
        generate.assert_not_called()
    app.quit()


def test_edit_during_first_locked_render_is_applied_on_unlock(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.current_video_path = str(tmp_path / "input.mp4")
    window.clip_start_time, window.clip_end_time = 0.0, 1.0
    controller = window.render_controller
    window.preview_lock_button.click()
    destination = tmp_path / "pending.gif"
    destination.write_bytes(b"partial")
    controller._preview_job = _RenderProcessJob(
        QProcess(window),
        controller._resolve_render_spec(output_format="GIF"),
        destination,
    )
    window.output_speed_slider.setValue(150)
    assert controller._preview_job is None
    assert not destination.exists()
    with patch.object(controller, "generate_gif_preview") as generate:
        window.preview_lock_button.click()
        generate.assert_called_once_with()
    app.quit()


def test_main_window_keeps_preview_controller_callback_adapters() -> None:
    """Cached-frame preview playback must retain its Qt timer callbacks."""
    app = QApplication.instance() or QApplication([])
    window = MainWindow()

    with patch.object(window.preview_controller, "on_cached_frame_timeout") as cached:
        window._on_cached_frame_timeout()
        cached.assert_called_once_with()

    with patch.object(window.preview_controller, "on_preview_frame_changed") as changed:
        window._on_preview_frame_changed(3)
        changed.assert_called_once_with(3)

    app.quit()


def test_resize_preserves_selection_settings_and_sidebar_widths() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.show()
    window.resize(1440, 900)
    app.processEvents()
    window.seek_slider.setRange(0, 100)
    window.seek_slider.set_total_frames(101)
    window.seek_slider.set_selection(12, 70)
    window.output_speed_slider.setValue(150)
    window.preview_lock_button.setChecked(True)
    window.preview_splitter.setSizes([310, 780, 330])
    app.processEvents()
    sizes = window.preview_splitter.sizes()
    selection = window.seek_slider.selection()
    try:
        for width, height in ((1050, 800), (640, 500), (760, 540)):
            window.resize(width, height)
            app.processEvents()
            for name in ("source", "settings"):
                window.workspace.toggle_panel(name)
                app.processEvents()
                panel = window.workspace.panels[name]
                assert panel.isVisible()
                if name == "settings":
                    assert panel.horizontalScrollBar().maximum() == 0
                assert window.workspace.rect().contains(window.workspace.drawer.geometry())
                assert window.preview_splitter.count() == 2
                drawer_rect = window.workspace.drawer.rect()
                drawer_rect.moveTopLeft(
                    window.workspace.drawer.mapTo(window.workspace, drawer_rect.topLeft())
                )
                preview_rect = window.gif_preview_label.rect()
                preview_rect.moveTopLeft(
                    window.gif_preview_label.mapTo(
                        window.workspace, preview_rect.topLeft()
                    )
                )
                assert not drawer_rect.intersects(preview_rect)
            window.workspace.close_drawer()
            assert window.more_button.isVisible()
            assert window.generate_preview_button.isVisible()
            assert window.export_button.isVisible()
            assert window.gif_preview_play_pause_button.isVisible()
            assert window.seek_slider.selection() == selection
            assert window.output_speed_slider.value() == 150
            assert window.preview_lock_button.isChecked()
        window.resize(1440, 900)
        app.processEvents()
        assert not window.workspace.compact
        assert window.preview_splitter.sizes() == sizes
        window.workspace.buttons["source"].click()
        app.processEvents()
        assert window.workspace.panels["source"].isHidden()
        window.workspace.buttons["source"].click()
        assert window.workspace.panels["source"].isVisible()
    finally:
        window.close()


def test_source_video_fits_without_scrolling_and_controls_stay_visible() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.show()
    panel = window.preview_panel
    image = QImage(1920, 1080, QImage.Format_RGB32)
    image.fill(Qt.red)
    panel.animation_widget.set_frame(image)
    try:
        for width, height in ((1440, 500), (640, 500), (1050, 800)):
            window.resize(width, height)
            app.processEvents()
            if window.workspace.compact and window.workspace.active_panel != "source":
                window.workspace.toggle_panel("source")
            for surface in (panel.video_widget, panel.animation_widget):
                panel.source_stack.setCurrentWidget(surface)
                app.processEvents()
                for widget in (surface, window.play_button, window.playback_speed_combo,
                               window.mute_button, window.seek_slider):
                    assert widget.isVisible()
                    rect = widget.rect()
                    rect.moveTopLeft(widget.mapTo(window.workspace, rect.topLeft()))
                    assert window.workspace.rect().contains(rect)
                assert surface.height() <= panel.height()
            assert panel.animation_widget.alignment() == Qt.AlignCenter
            assert panel.video_widget.aspectRatioMode() == Qt.KeepAspectRatio
            pixmap = panel.animation_widget.pixmap()
            assert pixmap.width() <= panel.animation_widget.width()
            assert pixmap.height() <= panel.animation_widget.height()
            assert window.clip_selection_label.geometry().bottom() <= panel.height()
            assert not hasattr(panel, "content_scroll")
    finally:
        window.close()
