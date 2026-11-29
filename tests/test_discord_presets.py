"""Preset application, encoded compatibility and safe save behavior."""
import os
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QImageReader
from PySide6.QtWidgets import QApplication

from gifmaker.gui.main_window import MainWindow
from gifmaker.models.discord_presets import PRESETS, artifact_issues, settings_issues
from gifmaker.models.render_settings import RenderSettings, RenderSpec
from gifmaker.models.subtitles import Caption, SubtitleDocument
from gifmaker.models.video_info import VideoInfo
from gifmaker.services.webp_render import prepare_job
from gifmaker.sources import load_source
from tests.test_preview_formats import webp_ffmpeg
from tests.test_webp_output import finish_job


@pytest.fixture
def window():
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.current_video_path = str(Path(__file__).parent / "fixtures/small_floor_landscape.mp4")
    w._current_video_info = VideoInfo(10, 640, 360, 30, "h264")
    w.clip_start_time, w.clip_end_time = 0.5, 1.5
    yield w
    w.close()
    app.processEvents()


@pytest.mark.parametrize("key,fmt,dimensions", [("emoji", "GIF", (128,128)), ("sticker", "GIF", (320,320)), ("chat", "WebP", (640,360)), ("soundboard", "MP3", None)])
def test_apply_and_manual_changes(window, key, fmt, dimensions):
    w = window
    p = w.export_controls_panel
    w.output_speed_slider.setValue(150)
    p.discord_preset_combo.setCurrentIndex(p.discord_preset_combo.findData(key))
    spec = w.render_controller._resolve_render_spec()
    assert spec.discord_preset == key
    assert spec.output_format == fmt
    assert spec.settings.playback_speed == 1.5
    assert (w.clip_start_time, w.clip_end_time) == (.5, 1.5)
    assert not settings_issues(spec)
    if dimensions:
        assert (spec.settings.width, spec.settings.height) == dimensions
    if key in ("emoji", "sticker"):
        assert w._current_crop == (140, 0, 360, 360)
        w.export_width_input.setValue(200)
        assert settings_issues(w.render_controller._resolve_render_spec())
        assert "Needs attention" in p.discord_feedback.text()
        p.discord_apply_button.click()
        assert not settings_issues(w.render_controller._resolve_render_spec())
    p.discord_preset_combo.setCurrentIndex(0)
    assert not w.render_controller._resolve_render_spec().discord_preset


def test_speed_duration_boundaries_and_wrong_format():
    base = RenderSpec("input.mp4", "GIF", RenderSettings(0,10, fps=15, width=320,height=320, playback_speed=2), discord_preset="sticker")
    assert not settings_issues(base)
    assert settings_issues(replace(base, settings=RenderSettings(0,10.01,fps=15,width=320,height=320,playback_speed=2)))
    assert settings_issues(replace(base, output_format="WebP"))


@pytest.mark.parametrize("captions", [False, True])
def test_webp_to_discord_gif_preserves_alpha_and_timing(tmp_path, monkeypatch, captions):
    binary = webp_ffmpeg()
    if not binary or not shutil.which("webpmux"):
        pytest.skip("WebP tools required")
    monkeypatch.setenv("GIFMAKER_FFMPEG", binary)
    source_path = Path(__file__).parent / "fixtures/webp_input/transparent.webp"
    app = QApplication.instance() or QApplication([])
    with load_source(source_path) as source:
        document = SubtitleDocument((Caption(0,750,"Hi"),)) if captions else SubtitleDocument()
        spec = RenderSpec(str(source_path), "GIF", RenderSettings(0,.75,fps=20,width=128,height=128,sharpness_preset="off"), document, "emoji")
        workspace, command = prepare_job(source,spec)
        with workspace:
            subprocess.run(command, check=True, capture_output=True, text=True)
            output = Path(workspace.name)/"result.gif"
            assert not artifact_issues(spec,output)
            reader = QImageReader(str(output))
            assert reader.size().width() == 128
            elapsed = 0
            while True:
                image = reader.read()
                if image.isNull():
                    break
                assert image.pixelColor(0, 0).alpha() == 0
                elapsed += reader.nextImageDelay()
            assert elapsed == pytest.approx(750,abs=20)
    app.processEvents()


def test_measured_preview_reuse_and_rejected_export_preserves_destination(window, tmp_path, monkeypatch):
    if not shutil.which("ffmpeg"):
        pytest.skip("FFmpeg required")
    w = window
    panel = w.export_controls_panel
    panel.discord_preset_combo.setCurrentIndex(panel.discord_preset_combo.findData("emoji"))
    w.generate_gif_preview()
    finish_job(w.render_controller,"_preview_job")
    assert w._last_preview_spec is not None, w.export_status_label.text()
    assert "Ready" in panel.discord_feedback.text()
    destination = tmp_path / "emoji.gif"
    w.render_controller._copy_preview(destination)
    assert destination.read_bytes() == w._preview_temp_file.read_bytes()
    data = destination.read_bytes()
    boundary = tmp_path / "boundary.gif"
    boundary.write_bytes(data + b"\0" * (PRESETS["emoji"].max_bytes - len(data)))
    assert not artifact_issues(w._last_preview_spec, boundary)
    with boundary.open("ab") as stream:
        stream.write(b"\0")
    assert any("too large" in issue for issue in artifact_issues(w._last_preview_spec, boundary))
    monkeypatch.setitem(PRESETS,"emoji",replace(PRESETS["emoji"],max_bytes=1))
    destination.write_bytes(b"existing")
    w.render_controller._copy_preview(destination)
    assert destination.read_bytes() == b"existing"
    assert "too large" in w.export_status_label.text()
    # The direct render is staged, validated and rejected before replacement too.
    w.render_controller._export_source(destination,w.render_controller._resolve_render_spec())
    finish_job(w.render_controller,"_export_job")
    assert destination.read_bytes() == b"existing"
    assert "too large" in w.export_status_label.text()


def test_soundboard_overlong_selection_is_explained_without_trimming(window):
    w = window
    w.clip_start_time,w.clip_end_time=0,10
    p=w.export_controls_panel
    p.discord_preset_combo.setCurrentIndex(p.discord_preset_combo.findData("soundboard"))
    assert w.clip_end_time == 10
    assert "Shorten" in p.discord_feedback.text()
    w.export_gif_from_selection()
    assert "Shorten" in w.export_status_label.text()


def test_soundboard_render_and_direct_save_use_captured_target(window, tmp_path):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("FFmpeg tools required")
    source = tmp_path / "sound.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=16x16:d=2",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-shortest", str(source)], check=True)
    w = window
    w.current_video_path = str(source)
    panel = w.export_controls_panel
    panel.discord_preset_combo.setCurrentIndex(panel.discord_preset_combo.findData("soundboard"))
    w.generate_gif_preview()
    finish_job(w.render_controller, "_preview_job")
    assert w._last_preview_spec is not None, w.export_status_label.text()
    assert "Ready" in panel.discord_feedback.text()
    assert not artifact_issues(w._last_preview_spec, w._preview_temp_file)
    target = tmp_path / "sound.mp3"
    spec = w.render_controller._resolve_render_spec()
    w.render_controller._export_source(target, spec)
    panel.discord_preset_combo.setCurrentIndex(0)
    finish_job(w.render_controller, "_export_job")
    assert target.is_file()
    assert not artifact_issues(spec, target)
    assert "Export complete" in w.export_status_label.text()
