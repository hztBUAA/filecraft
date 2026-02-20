"""Media format converters (audio/video).

Requires ``ffmpeg`` on PATH. All conversions gracefully skip registration
if ffmpeg is not found so the rest of FileCraft keeps working.
"""

from __future__ import annotations

from pathlib import Path

from filecraft.converter import register_pair
from filecraft.utils import has_ffmpeg, run_external, ProgressContext

if has_ffmpeg():

    def _ffmpeg_convert(input_path: Path, output_path: Path) -> None:
        """Generic ffmpeg-based conversion."""
        with ProgressContext(f"Converting {input_path.name} -> {output_path.name}"):
            run_external([
                "ffmpeg", "-y",
                "-i", str(input_path),
                str(output_path),
            ])

    def _mp4_to_gif(input_path: Path, output_path: Path) -> None:
        """MP4 -> GIF with reasonable quality/size defaults."""
        with ProgressContext(f"Converting {input_path.name} -> GIF"):
            run_external([
                "ffmpeg", "-y",
                "-i", str(input_path),
                "-vf", "fps=15,scale=480:-1:flags=lanczos",
                "-gifflags", "+transdiff",
                str(output_path),
            ])

    # Audio conversions: MP3 <-> WAV <-> OGG
    _AUDIO_FORMATS = ("mp3", "wav", "ogg", "flac", "aac", "m4a", "wma")
    for _src in _AUDIO_FORMATS:
        for _dst in _AUDIO_FORMATS:
            if _src != _dst:
                register_pair(_src, _dst, _ffmpeg_convert)

    # Video -> GIF
    for _vfmt in ("mp4", "webm", "avi", "mov", "mkv"):
        register_pair(_vfmt, "gif", _mp4_to_gif)

    # Video <-> Video
    _VIDEO_FORMATS = ("mp4", "webm", "avi", "mov", "mkv")
    for _src in _VIDEO_FORMATS:
        for _dst in _VIDEO_FORMATS:
            if _src != _dst:
                register_pair(_src, _dst, _ffmpeg_convert)

    # Video -> Audio (extract audio track)
    for _vfmt in _VIDEO_FORMATS:
        for _afmt in ("mp3", "wav", "ogg", "aac"):
            register_pair(_vfmt, _afmt, _ffmpeg_convert)
