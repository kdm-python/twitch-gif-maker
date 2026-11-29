"""Discord export targets and validation, independent of GUI state.

Requirements checked against Discord documentation on 2026-11-29.
https://docs.discord.com/developers/resources/sticker
https://support.discord.com/hc/en-us/articles/360036479811
https://discord.com/blog/how-to-use-the-discord-soundboard-add-more-sounds
https://support.discord.com/hc/en-us/articles/211866427
"""
from dataclasses import dataclass
from math import ceil
from pathlib import Path

from gifmaker.models.render_settings import RenderSpec


@dataclass(frozen=True)
class DiscordPreset:
    key: str
    label: str
    output_format: str
    max_bytes: int
    description: str
    square_size: int | None = None
    max_duration: float | None = None
    fps: int = 15


PRESETS = {
    preset.key: preset for preset in (
        DiscordPreset("chat", "Chat attachment", "WebP", 10_000_000,
                      "Chat upload · under 10 MB · account limits may vary"),
        DiscordPreset("emoji", "Animated emoji", "GIF", 256 * 1024 - 1,
                      "Emoji · GIF · 128×128 · under 256 KB", square_size=128),
        DiscordPreset("sticker", "Animated sticker", "GIF", 512 * 1024,
                      "Sticker · GIF · 320×320 · up to 5s · up to 512 KB", square_size=320, max_duration=5),
        DiscordPreset("soundboard", "Soundboard", "MP3", 512 * 1024,
                      "Soundboard · MP3 · up to 5s · up to 512 KB", max_duration=5),
    )
}


def settings_issues(spec: RenderSpec) -> list[str]:
    preset = PRESETS.get(spec.discord_preset)
    if preset is None:
        return []
    s = spec.settings
    issues = []
    if spec.output_format != preset.output_format:
        issues.append(f"Choose {preset.output_format} for this target")
    if preset.square_size and (s.width, s.height) != (preset.square_size, preset.square_size):
        issues.append(f"Set size to {preset.square_size}×{preset.square_size}")
    duration = (s.end_seconds - s.start_seconds) / s.playback_speed
    if spec.output_format != "MP3":
        duration = ceil(duration * s.fps - 1e-9) / s.fps
    if preset.max_duration and duration > preset.max_duration + 1e-6:
        issues.append(f"Shorten the output to {preset.max_duration:g}s or less (currently {duration:.2f}s)")
    return issues


def artifact_issues(spec: RenderSpec, path: Path) -> list[str]:
    """Validate actual encoded bytes, geometry and duration before publishing."""
    preset = PRESETS.get(spec.discord_preset)
    issues = settings_issues(spec)
    if preset is None:
        return issues
    size = path.stat().st_size
    if size <= 0:
        return issues + ["Rendered file is empty"]
    if size > preset.max_bytes:
        advice = ("Shorten the clip" if spec.output_format == "MP3" else
                  "Shorten the clip or lower FPS" + (" or WebP quality" if spec.output_format == "WebP" else ""))
        issues.append(f"File is too large ({size:,} bytes; limit {preset.max_bytes:,}). {advice}")
    if spec.output_format == "MP3":
        # MP3 encoder delay/padding can make container duration exceed selection.
        import json
        import subprocess

        try:
            result = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                     "-of", "json", str(path)], capture_output=True, text=True, check=True, timeout=10)
            duration = float(json.loads(result.stdout)["format"]["duration"])
        except (OSError, subprocess.SubprocessError, ValueError, KeyError) as exc:
            raise ValueError("Could not verify encoded audio duration with ffprobe") from exc
    else:
        from PySide6.QtGui import QImageReader

        reader = QImageReader(str(path))
        if not reader.canRead():
            return issues + ["Rendered image cannot be read"]
        if bytes(reader.format()).decode().lower() != spec.output_format.lower():
            issues.append("Encoded image format does not match this target")
        if preset.square_size and (reader.size().width(), reader.size().height()) != (preset.square_size, preset.square_size):
            issues.append("Rendered dimensions do not match this target")
        duration = 0
        while not reader.read().isNull():
            duration += max(1, reader.nextImageDelay()) / 1000
    if preset.max_duration and duration > preset.max_duration + 1e-6:
        issues.append(f"Encoded duration is {duration:.3f}s; shorten the clip slightly to stay within {preset.max_duration:g}s")
    return issues
