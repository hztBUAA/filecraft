"""Utility helpers: file detection, progress bars, and dependency checks."""

from __future__ import annotations

import mimetypes
import os
import shutil
import subprocess
from pathlib import Path
from typing import Optional


def get_file_size_str(path: Path) -> str:
    """Return a human-readable file size string."""
    size = path.stat().st_size
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} PB"


def detect_format(path: Path) -> str:
    """Detect file format from extension (lowercase, no dot)."""
    suffix = path.suffix.lower()
    # Handle compound extensions
    name_lower = path.name.lower()
    if name_lower.endswith(".tar.gz"):
        return "tar.gz"
    if name_lower.endswith(".tar.bz2"):
        return "tar.bz2"
    if name_lower.endswith(".tar.xz"):
        return "tar.xz"
    return suffix.lstrip(".")


def guess_mime_type(path: Path) -> Optional[str]:
    """Guess MIME type for a file."""
    mime, _ = mimetypes.guess_type(str(path))
    return mime


def has_command(cmd: str) -> bool:
    """Check if an external command is available on PATH."""
    return shutil.which(cmd) is not None


def has_ffmpeg() -> bool:
    """Check if ffmpeg is available."""
    return has_command("ffmpeg")


def has_7z() -> bool:
    """Check if 7z is available."""
    return has_command("7z")


def check_optional_import(module_name: str) -> bool:
    """Check if a Python package is importable."""
    try:
        __import__(module_name)
        return True
    except ImportError:
        return False


def run_external(cmd: list[str], timeout: int = 300) -> subprocess.CompletedProcess:
    """Run an external command, raising on failure."""
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=True,
    )


def ensure_parent_dir(path: Path) -> None:
    """Ensure the parent directory of a path exists."""
    path.parent.mkdir(parents=True, exist_ok=True)


def file_metadata(path: Path) -> dict:
    """Gather basic metadata about a file."""
    stat = path.stat()
    return {
        "name": path.name,
        "path": str(path.resolve()),
        "size": get_file_size_str(path),
        "size_bytes": stat.st_size,
        "format": detect_format(path),
        "mime_type": guess_mime_type(path) or "unknown",
        "modified": stat.st_mtime,
    }


# ---------------------------------------------------------------------------
# Progress helper (uses Rich if available, otherwise a simple fallback)
# ---------------------------------------------------------------------------


class ProgressContext:
    """Minimal progress-bar context manager.

    Uses Rich if installed, otherwise prints a simple status line.
    """

    def __init__(self, description: str = "Converting", total: Optional[int] = None):
        self.description = description
        self.total = total
        self._rich_progress = None
        self._task_id = None

    def __enter__(self):
        try:
            from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn

            cols = [SpinnerColumn(), TextColumn("[bold blue]{task.description}")]
            if self.total:
                cols.append(BarColumn())
                cols.append(TextColumn("[progress.percentage]{task.percentage:>3.0f}%"))
            self._rich_progress = Progress(*cols)
            self._rich_progress.__enter__()
            self._task_id = self._rich_progress.add_task(
                self.description, total=self.total
            )
        except ImportError:
            print(f"  {self.description}...", end="", flush=True)
        return self

    def advance(self, n: int = 1):
        if self._rich_progress is not None and self._task_id is not None:
            self._rich_progress.advance(self._task_id, n)

    def __exit__(self, *exc):
        if self._rich_progress is not None:
            self._rich_progress.__exit__(*exc)
        else:
            print(" done.")
        return False
