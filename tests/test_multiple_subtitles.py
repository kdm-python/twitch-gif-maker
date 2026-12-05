"""Multiple independently editable flash-ups using the existing subtitle pipeline."""
import os
import subprocess
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from gifmaker.models.render_settings import RenderSettings, RenderSpec
from gifmaker.models.subtitles import Caption, SubtitleDocument
from gifmaker.services.subtitle_compositor import compose_subtitles
from gifmaker.services.subtitle_render import prepare_job as prepare_video
from gifmaker.services.webp_render import prepare_job as prepare_animation
from gifmaker.sources import load_source
from tests.test_subtitle_editing import open_editor
from tests.test_subtitle_render import encoder  # noqa: F401 - shared encoder fixture
from tests.test_subtitle_workspace import dispose, preview_window


def test_add_select_independent_edit_reopen_and_delete_all():
    app = QApplication.instance() or QApplication([])
    window = preview_window()
    try:
        dialog = open_editor(app, window)
        dialog._set_text("First")
        dialog.slider.set_selection(0, 2)
        first = dialog.document.captions[0]
        dialog.add_caption_button.click()
        assert dialog.active_caption_index == 1
        assert dialog.slider.selection() == (2, 3)
        assert dialog.text_input.hasFocus()
        QTest.keyClicks(dialog.text_input, "Second")
        dialog.bold_button.setChecked(True)
        second = dialog.document.captions[1]
        assert (second.start_ms, second.end_ms) == (350, 750)
        assert second.bold
        assert dialog.document.captions[0] == first
        dialog.caption_combo.setCurrentIndex(0)
        assert dialog.slider.selection() == (0, 2)
        assert dialog.text_input.text() == "First"
        assert not dialog.bold_button.isChecked()
        dialog._set_text("First edited")
        assert dialog.document.captions[1] == second
        saved = dialog.document
        with patch.object(window.render_controller, "generate_gif_preview") as render:
            dialog.close()
            assert render.call_args.kwargs["spec"].subtitles == saved
        reopened = open_editor(app, window)
        assert reopened.caption_combo.count() == 2
        assert reopened.document == saved
        reopened.caption_combo.setCurrentIndex(1)
        assert reopened.slider.selection() == (2, 3)
        assert reopened.bold_button.isChecked()
        reopened.delete_caption_button.click()
        assert reopened.document.captions == (saved.captions[0],)
        reopened.delete_caption_button.click()
        assert not reopened.document.captions
        assert not reopened.slider.isEnabled()
        assert not reopened.text_controls.isEnabled()
        assert reopened.add_caption_button.isEnabled()
        reopened.add_caption_button.click()
        assert len(reopened.document.captions) == 1
        assert reopened.document.captions[0].text == ""
        assert reopened.slider.isEnabled()
        with patch.object(window.render_controller, "generate_gif_preview"):
            reopened.close()
        assert not window.subtitle_controller.render_document().captions
    finally:
        dispose(window)


def test_canvas_selects_and_edits_other_visible_caption():
    app = QApplication.instance() or QApplication([])
    window = preview_window()
    try:
        dialog = open_editor(app, window)
        dialog._edit_caption(text="Upper", y=.3)
        first = dialog.document.captions[0]
        dialog.add_caption()
        dialog._edit_caption(text="Lower", y=.85)
        dialog.caption_combo.setCurrentIndex(0)
        dialog.player.seek(100)
        app.processEvents()
        rect = dialog.surface.caption_rect(1)
        assert not rect.isEmpty()
        QTest.mouseClick(dialog.surface, Qt.LeftButton, pos=rect.center().toPoint())
        assert dialog.active_caption_index == 1
        assert dialog.caption_combo.currentIndex() == 1
        assert dialog.player.position_ms == 100
        assert dialog.surface.editor.isVisible()
        QTest.keyClicks(dialog.surface.editor, "Selected second")
        assert dialog.document.captions[1].text == "Selected second"
        assert dialog.document.captions[0] == first
    finally:
        dispose(window)


@pytest.mark.usefixtures("encoder")
@pytest.mark.parametrize("source_kind", ["video", "animation"])
@pytest.mark.parametrize("output_format", ["WebP", "GIF"])
def test_multiple_caption_pixels_match_compositor_through_real_encoders(source_kind, output_format):
    app = QApplication.instance() or QApplication([])
    fixtures = Path(__file__).parent / "fixtures"
    path = fixtures / ("small_floor_landscape.mp4" if source_kind == "video" else
                       "webp_input/transparent.webp")
    document = SubtitleDocument((Caption(0, 350, "First", y=.3),
                                 Caption(100, 750, "Second", y=.9, color="#ffd700", bold=True)))
    spec = RenderSpec(str(path), output_format,
                      RenderSettings(0, .75, fps=20, width=160, height=120, sharpness_preset="off"), document)
    source = load_source(path) if source_kind == "animation" else None
    try:
        workspace, command = prepare_animation(source, spec) if source else prepare_video(spec)
        with workspace:
            subprocess.run(command, check=True, capture_output=True, text=True)
            directory = Path(workspace.name)
            frames = sorted((directory / "visual").glob("frame-*.png"))
            assert len(frames) == 15
            for index, frame in enumerate(frames):
                clean = QImage(str(frame))
                actual = QImage(str(directory / "captioned" / frame.name))
                expected = compose_subtitles(clean, document, index * 50)
                assert actual.convertToFormat(expected.format()) == expected
            suffix = ".webp" if output_format == "WebP" else ".gif"
            assert (directory / f"result{suffix}").stat().st_size > 0
    finally:
        if source:
            source.close()
    app.processEvents()


def test_selecting_trimmed_out_caption_keeps_other_timing_unchanged():
    app = QApplication.instance() or QApplication([])
    window = preview_window()
    first = Caption(100, 350, "Inside")
    second = Caption(1500, 1700, "Outside")
    window.subtitle_controller.document = SubtitleDocument((first, second))
    try:
        dialog = open_editor(app, window)
        dialog.caption_combo.setCurrentIndex(1)
        assert "outside" in dialog.status.text()
        assert dialog.document.captions == (first, second)
        assert dialog.surface.caption_rect().isEmpty()
        dialog.slider.set_selection(0, 1)
        assert dialog.document.captions[0] == first
        assert (dialog.document.captions[1].start_ms, dialog.document.captions[1].end_ms) == (0, 100)
    finally:
        dispose(window)
