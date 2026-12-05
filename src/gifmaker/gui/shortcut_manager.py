"""
Centralized keyboard shortcut bindings for the GIF Maker window.

Keyboard mappings:

- Video player
    - Left arrow: Move video playback backward by 1 frame
    - Right arrow: Move video playback forward by 1 frame
    - Space: Toggle video playback
    - m: Toggle mute
    - Comma: Decrease playback speed
    - Period: Increase playback speed
- Start and end frame controls
    - c: Set the start frame to the current video frame
    - z: Move the start frame backward by 1 frame
    - x: Move the start frame forward by 1 frame
    - v: Set the end frame to the current video frame
    - b: Move the end frame backward by 1 frame
    - n: Move the end frame forward by 1 frame
- File management
    - Shift+O: Open a video file
    - Shift+E: Export the GIF
- Output preview controls
    - Shift+G: Generate an output preview
    - p: Toggle output preview playback
    - s: Open subtitle workspace for a generated WebP preview
    - a: Apply the current crop to the output preview
    - r: Reset the crop on the output preview
    - [: Decrease output speed
    - ]: Increase output speed
- Work mode
    - l: Toggle live update or static mode
- Workspace
    - i: Show or hide the source panel
    - o: Show or hide the settings panel
    - Shift+H: Give the source the full workspace
    - Shift+J: Split source and output equally
    - Shift+K: Give the output preview the full workspace

Live mode: automatically apply changes to the output preview as you adjust settings.
Static mode: will only apply changes when you explicitly generate the output preview.

"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut

if TYPE_CHECKING:
    from gifmaker.gui.main_window import MainWindow


# The File > Shortcuts window uses this same grouped list.  Add a shortcut here
# whenever its binding is added below so the in-app reference stays accurate.
SHORTCUT_HELP: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    (
        "Video player",
        (
            ("Left arrow", "Move video playback backward by 1 frame"),
            ("Right arrow", "Move video playback forward by 1 frame"),
            ("Space", "Toggle video playback"),
            ("M", "Toggle mute"),
            ("Comma", "Decrease source playback speed"),
            ("Period", "Increase source playback speed"),
        ),
    ),
    (
        "Start and end frame controls",
        (
            ("C", "Set the start frame to the current video frame"),
            ("Z", "Move the start frame backward by 1 frame"),
            ("X", "Move the start frame forward by 1 frame"),
            ("V", "Set the end frame to the current video frame"),
            ("B", "Move the end frame backward by 1 frame"),
            ("N", "Move the end frame forward by 1 frame"),
        ),
    ),
    (
        "File management",
        (
            ("Shift+O", "Open a video file"),
            ("Shift+L", "Open a Twitch clip"),
            ("Shift+E", "Export the GIF or WebP"),
        ),
    ),
    (
        "Output preview controls",
        (
            ("Shift+G", "Generate an output preview"),
            ("P", "Toggle output preview playback"),
            ("S", "Open subtitle workspace (WebP preview)"),
            ("A", "Apply the current crop to the output preview"),
            ("R", "Reset the crop on the output preview"),
            ("[", "Decrease output speed"),
            ("]", "Increase output speed"),
        ),
    ),
    ("Work mode", (("L", "Toggle live preview / locked preview"),)),
    (
        "Workspace",
        (
            ("I", "Show or hide the source panel"),
            ("O", "Show or hide the settings panel"),
            ("Shift+H", "Source fills the workspace"),
            ("Shift+J", "Split source and output preview 50/50"),
            ("Shift+K", "Output preview fills the workspace"),
        ),
    ),
)


class ShortcutManager:
    """Register and expose the main window's keyboard shortcuts."""

    def __init__(self, window: MainWindow) -> None:
        self.window = window
        self.shortcuts: dict[str, QShortcut] = {}

        # Video player
        self._register("left", Qt.Key.Key_Left, window._shortcut_left)
        self._register("right", Qt.Key.Key_Right, window._shortcut_right)
        self._register("play_pause", Qt.Key.Key_Space, window._shortcut_play_pause)
        self._register("toggle_mute", Qt.Key.Key_M, window._shortcut_toggle_mute)
        self._register("subtitles", Qt.Key.Key_S, window.open_subtitles).setAutoRepeat(False)
        self._register("speed_down", Qt.Key.Key_Comma, window._shortcut_speed_down)
        self._register("speed_up", Qt.Key.Key_Period, window._shortcut_speed_up)

        # Start and end frame controls
        self._register("start_set", Qt.Key.Key_C, window._shortcut_start_set)
        self._register("start_left", Qt.Key.Key_Z, window._shortcut_start_left)
        self._register("start_right", Qt.Key.Key_X, window._shortcut_start_right)
        self._register("end_set", Qt.Key.Key_V, window._shortcut_end_set)
        self._register("end_left", Qt.Key.Key_B, window._shortcut_end_left)
        self._register("end_right", Qt.Key.Key_N, window._shortcut_end_right)

        # File management
        self._register(
            "open_file",
            QKeySequence(Qt.SHIFT | Qt.Key.Key_O),
            window._shortcut_open_file,
        )
        self._register(
            "open_clip",
            QKeySequence(Qt.SHIFT | Qt.Key.Key_L),
            window._shortcut_open_clip,
        )
        self._register(
            "export_file",
            QKeySequence(Qt.SHIFT | Qt.Key.Key_E),
            window._shortcut_export_file,
        )

        self._register(
            "generate_gif_preview",
            QKeySequence(Qt.SHIFT | Qt.Key.Key_G),
            window._shortcut_generate_gif_preview,
        )
        self._register(
            "toggle_gif_preview_playback",
            Qt.Key.Key_P,
            window._shortcut_toggle_gif_preview_playback,
        )

        # GIF preview controls
        self._register("apply_crop", Qt.Key.Key_A, window._shortcut_apply_crop)
        self._register("reset_crop", Qt.Key.Key_R, window._shortcut_reset_crop)
        self._register(
            "toggle_preview_lock", Qt.Key.Key_L, window.preview_lock_button.toggle
        ).setAutoRepeat(False)

        # Workspace panels
        self._register(
            "toggle_source_panel",
            Qt.Key.Key_I,
            lambda: window.workspace.toggle_panel("source"),
        ).setAutoRepeat(False)
        self._register(
            "toggle_settings_panel",
            Qt.Key.Key_O,
            lambda: window.workspace.toggle_panel("settings"),
        ).setAutoRepeat(False)
        for name, key, mode in (
            ("source_full", Qt.Key.Key_H, "source"),
            ("equal_split", Qt.Key.Key_J, "split"),
            ("preview_full", Qt.Key.Key_K, "preview"),
        ):
            self._register(
                name,
                QKeySequence(Qt.SHIFT | key),
                lambda selected=mode: window.workspace.set_view_mode(selected),
            ).setAutoRepeat(False)

        self._register(
            "output_speed_down",
            Qt.Key.Key_BracketLeft,
            window._shortcut_output_speed_down,
        )
        self._register(
            "output_speed_up",
            Qt.Key.Key_BracketRight,
            window._shortcut_output_speed_up,
        )

    def _register(
        self,
        name: str,
        key: QKeySequence | Qt.Key,
        callback: Callable[[], None],
    ) -> QShortcut:
        sequence = QKeySequence(key)
        shortcut = QShortcut(sequence, self.window)
        shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
        # Keep the native key-repeat events generated while a key is held.
        shortcut.setAutoRepeat(True)
        shortcut.activated.connect(callback)
        self.shortcuts[name] = shortcut
        return shortcut
