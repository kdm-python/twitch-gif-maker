# GIF Maker

Install the project and its dependencies with `poetry install`. The application also requires `ffmpeg` and `ffprobe` on your PATH.

Opening animated WebP sources also requires the libwebpdemux shared library to be installed and discoverable. WebP inputs support playback, trimming, preview generation, and WebP or GIF export. MP4 inputs also support MP3 extraction.

Some WebP selections contain only an unchanged picture. These need the `webpmux` executable to preserve their animation duration. Install it alongside libwebp or set `GIFMAKER_WEBPMUX` to its executable path. GIF Maker reports an error if it is needed and unavailable.

WebP previews and exports require an FFmpeg build with the `libwebp_anim` encoder. Check it with `ffmpeg -hide_banner -encoders | grep libwebp_anim`. If your usual FFmpeg lacks it, install a build with libwebp support; on macOS with Homebrew, `brew install ffmpeg-full` is one option. Tell GIF Maker which executable to use before launching it:

```sh
export GIFMAKER_FFMPEG="$(brew --prefix ffmpeg-full)/bin/ffmpeg"
poetry run gifmaker
```

Add the `export` line to your shell's startup file (such as `~/.zshrc`) to keep it for future terminal sessions. `ffprobe` must still be available on PATH. The variable affects GIF Maker, not other programs. Verify your chosen executable with `"$GIFMAKER_FFMPEG" -hide_banner -encoders | grep libwebp_anim`.

Run `poetry run gifmaker`, or use the installed `gifmaker` command when the Poetry environment is on your PATH:

```sh
gifmaker --file /path/to/video.mp4
gifmaker --twitch-clip 'https://clips.twitch.tv/ClipSlug'
```

Use `poetry run gifmaker --help` to see the command-line options. Both arguments validate the input before the application opens. Twitch clips are downloaded to temporary storage and kept for the duration of the application session.

Inside the application, choose **Open Video File** or **Open Twitch Clip**. Their keyboard shortcuts are **Shift+O** and **Shift+L**. Twitch clip downloads require an internet connection and depend on the clip being accessible to yt-dlp.

## Preview workflow

The output preview fills the main workspace. On wide windows, drag the dividers to adjust the Source and Settings sidebars, or use their buttons to hide them. Press **I** to toggle Source and **O** to toggle Settings. On narrower windows, those buttons and shortcuts open one panel beside the preview; the preview moves and scales to remain fully visible. **Close** or the same shortcut returns the preview to the full width. Settings scrolls on shorter windows. The source video stays centered and scales to fit without scrolling, with playback and timeline controls pinned at the bottom. The source timeline and file details live in Source, and Discord presets, output timing, image settings, and crop actions live in Settings. Preview playback, the preview lock, Generate Preview, and Export stay visible along the bottom. On smaller windows, **More** contains file opening and subtitles. Hover over truncated status text to read it in full.

The app starts wide enough to show all panels when your display has room. **Shift+H** gives Source the full workspace, **Shift+J** splits Source and Output Preview exactly 50/50, and **Shift+K** gives Output Preview the full workspace. These views hide Settings and keep the app's window and toolbar in place. **I** and **O** continue to toggle the panels. Live preview updates preserve your chosen divider widths.

Select the start and end of a clip, adjust the output settings, and choose **Generate Preview** (or **Shift+G**). The output preview is separate from the source video player and uses the selected WebP or GIF format and its render settings, including WebP quality. After the first preview, changes to the selection and output settings update it automatically. Export reuses an identical current preview; otherwise it renders the current settings.

The padlock at the bottom left controls preview updates; press **L** to toggle it from the keyboard. An open lock means live updates are enabled. A closed, coloured lock means the preview is locked: adjust as many settings or crop selections as you like, and the displayed animation keeps playing with its previous settings. Press **Generate Preview** to apply the current settings once; the lock stays closed. Alternatively, unlock it to apply pending changes and resume live updates. Locking before the first preview lets you work entirely with manual generation. The output summary still reflects the current controls, and Export uses the current settings even if the preview is out of date.

The output FPS controls animation cadence: FFmpeg drops or repeats source frames as needed, rather than creating new motion. Choosing a rate above the source FPS will not add detail. The timeline uses the source's average frame rate, so frame stepping and selection boundaries can be approximate for variable-frame-rate video.

For WebP, **Balanced** is the default quality and aims for a useful compromise between detail and size. **Small file** trades some detail for a smaller file; **High quality** retains more detail at a larger size. All three use lossy WebP encoding. Compare them in the output preview at the intended display size: the effect depends on the clip's texture and motion. These choices do not affect GIF output.

The output summary shows a rough size estimate until a preview matches the current settings. It then shows the measured preview file size; hover over the summary for the exact byte count. Changing settings while locked returns the summary to an estimate until the preview is updated. Estimates can be substantially different from the final size because video content affects compression.

## Keyboard-first editing

GIF Maker has a vim-adjacent, keyboard-first workflow: single keys handle frequent editing actions, while Shift combinations open files and trigger larger actions. Use **File → Shortcuts** for the in-app reference, or **File → Documentation** to read this guide inside the app.

| Keys | Action |
| --- | --- |
| Left / Right | Move the source video one frame |
| Space / M | Play or pause the source video / toggle mute |
| Comma / Period | Decrease / increase source playback speed |
| C / Z / X | Set the start to the current frame / nudge it backward / forward |
| V / B / N | Set the end to the current frame / nudge it backward / forward |
| A / R | Apply / reset the crop (in locked mode, generate the preview to see it) |
| [ / ] | Decrease / increase output speed |
| L | Lock / unlock live preview updates |
| Shift+G | Generate the output preview |
| Shift+O / Shift+L | Open a video file / Twitch clip |
| Shift+E | Export GIF or WebP |

If your `gifmaker` shell command wraps Poetry, forward its arguments, for example:

```sh
gifmaker() {
    "$(cd /path/to/gifmaker && poetry env info --path)/bin/gifmaker" "$@"
}
```

## MP3 audio extraction

With an MP4 loaded, select **MP3** in the output format dropdown. The existing
selection markers choose the audio range, and **Output speed** changes its tempo
while preserving pitch. Image settings are replaced by **Volume** (0–200%) and
**Fade edges**, which adds short fades to soften abrupt cuts. Gain above 100%
can clip loud recordings. MP3 uses a fixed high-quality VBR setting.

**Generate Preview** creates a playable MP3 in the output preview, with a speaker
icon and the usual play/pause control. Audio previews loop and pause the source
player when started. Preview locking, automatic updates, and exporting an
identical preview work as they do for animated images. The output summary shows
audio duration and, after generation, measured file size.

MP3 extraction requires an audio track in the MP4 and an FFmpeg build with the
`libmp3lame` encoder. It is unavailable for WebP inputs. Captions and image
settings do not affect the extracted audio. Standalone audio-file input is not
supported.

## Discord presets

Load an MP4 or animated WebP, then choose a **Discord preset** above the output
controls. Choosing one applies its defaults; **Apply preset** reapplies them after
manual changes. Trim boundaries and output speed are preserved. Square targets
centre-crop the current source region, avoiding stretched faces or text. The
committed crop is visible in the generated preview. To frame a different region,
choose Custom, reset/draw a crop, then apply the square target again.

| Preset | Defaults and validation | Where to use the file |
| --- | --- | --- |
| Chat attachment | WebP, longest edge up to 640px, 15 FPS; 10 MB budget | Drag into a channel or DM |
| Animated emoji | GIF, centre crop, 128×128, 15 FPS; under 256 KB | Server Settings → Emoji → Upload Emoji |
| Animated sticker | GIF, centre crop, exactly 320×320, 15 FPS; up to 5 seconds and 512 KB | Server Settings → Stickers → Upload Sticker |
| Soundboard | MP3 with edge fades; up to 5 seconds and 512 KB; MP4 input required | Server Settings → Soundboard → Upload Sound |

The feedback below the preset shows its requirements. Generate a preview to
validate **actual encoded size and duration**. Before that, size remains
unverified. Output speed changes duration: a 6-second source selection at 2×
produces about 3 seconds of output. Frame timing and MP3 padding may extend an
encoded file slightly; if a five-second clip is rejected, trim a little more.

Settings remain editable while a target is selected. Conflicts, such as changing
a sticker to WebP or making it rectangular, appear in the feedback. Export
validates again, including when no preview was generated or the preview is
locked. A rejected export leaves an existing destination untouched. Choosing
**Custom** removes target validation and keeps the current editing settings.
Loading a different source resets the target to Custom.

These presets do not automatically compress to a byte budget. If a GIF is too
large, shorten the selection or lower FPS. Keep sticker dimensions at 320×320;
for emoji, tighter framing can also remove unnecessary background detail. Chat
WebP exports can additionally use Small file quality. Preview at actual Discord
size: small subjects and long captions can be hard to read as emoji.

A chat attachment is an ordinary message file, not a reusable server expression.
Emoji and stickers must be uploaded through their respective server settings by
the owner or a member with Create Expressions permission, and need free server
slots. Animated emoji availability and use depend on Discord subscription and
server rules. Stickers need a related Unicode emoji for suggestions. Soundboard
sounds are played in voice channels. Uploading does not happen automatically.

GIF preserves fully transparent regions from WebP input, but GIF only supports
on/off transparency; soft semi-transparent edges cannot match WebP exactly.
The presets do not remove a video's background. GIF caption export works, while
the caption editing workspace still requires generating a WebP preview first:
edit captions in Custom/WebP, then apply the Discord GIF preset.

Discord requirements were checked on 29 November 2026:
[emoji](https://support.discord.com/hc/en-us/articles/360036479811),
[stickers](https://docs.discord.com/developers/resources/sticker),
[Soundboard](https://discord.com/blog/how-to-use-the-discord-soundboard-add-more-sounds),
and [chat uploads](https://support.discord.com/hc/en-us/articles/211866427).
Chat upload limits can vary by account; the preset uses a conservative 10 MB
budget, and Custom remains available for other limits.

## Multiple subtitle flash-ups

Generate a WebP preview and open **Subtitles (S)**. Enter the first caption and
set its visibility with the timeline markers as before. Click **Add caption** to
create another flash-up, then enter its text and set its range. New captions keep
the selected caption's font, colour, size, position and styling. Their range
starts after the selected caption where possible and runs to the end of the
clip; if that caption already ends at the clip boundary, the new range starts at
the current preview frame. Adjust the markers to choose the desired end.

Use the **Caption** dropdown to revisit any caption. It shows each caption's text
and output-time range. Selecting one pauses playback, restores its controls and
markers, and seeks to its range. Clicking a visible caption on the canvas also
selects it without changing the displayed frame; click to edit or drag to move it.
When captions overlap, clicking selects the topmost one; use the dropdown to
select another. Each caption has independent timing, position and styling.

**Delete caption** removes only the selected caption. You can delete all captions
and add new ones again. Empty captions remain editing placeholders and do not
appear in exports. Return with **L** or close the editor to apply all captions.
They are retained when reopening the editor in the current source session, and
all are included in GIF/WebP preview and export. Caption visibility remains
start-inclusive and end-exclusive. Selecting a caption outside the current trim
shows a notice and preserves its original timing until you change its markers.
