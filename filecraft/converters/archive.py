"""Archive converters.

Supports ZIP, TAR.GZ / TGZ, TAR.BZ2, TAR.XZ, and 7Z (if ``7z`` is on PATH).

For archives, "conversion" means:
  - archive -> directory : extraction
  - directory -> archive : creation
  - archive A -> archive B : re-pack (extract then re-create)
"""

from __future__ import annotations

import os
import shutil
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

from filecraft.converter import register_pair
from filecraft.utils import has_7z, run_external, ProgressContext

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _extract_zip(archive: Path, dest: Path) -> None:
    with zipfile.ZipFile(str(archive), "r") as zf:
        zf.extractall(str(dest))


def _create_zip(source_dir: Path, output: Path) -> None:
    with zipfile.ZipFile(str(output), "w", zipfile.ZIP_DEFLATED) as zf:
        for root, _dirs, files in os.walk(source_dir):
            for fname in files:
                fpath = Path(root) / fname
                arcname = fpath.relative_to(source_dir)
                zf.write(fpath, arcname)


def _extract_tar(archive: Path, dest: Path, mode: str = "r:*") -> None:
    with tarfile.open(str(archive), mode) as tf:
        if sys.version_info >= (3, 12):
            tf.extractall(str(dest), filter="data")
        else:
            tf.extractall(str(dest))


def _create_tar(source_dir: Path, output: Path, mode: str = "w:gz") -> None:
    with tarfile.open(str(output), mode) as tf:
        for root, _dirs, files in os.walk(source_dir):
            for fname in files:
                fpath = Path(root) / fname
                arcname = fpath.relative_to(source_dir)
                tf.add(fpath, arcname)


def _extract_7z(archive: Path, dest: Path) -> None:
    run_external(["7z", "x", str(archive), f"-o{dest}", "-y"])


def _create_7z(source_dir: Path, output: Path) -> None:
    # 7z a output.7z source_dir/*
    run_external(["7z", "a", str(output), f"{source_dir}/*"])


# ---------------------------------------------------------------------------
# Cross-archive conversion (extract -> repack)
# ---------------------------------------------------------------------------

_EXTRACTORS: dict[str, callable] = {
    "zip": _extract_zip,
    "tar.gz": lambda a, d: _extract_tar(a, d, "r:gz"),
    "tgz": lambda a, d: _extract_tar(a, d, "r:gz"),
    "tar.bz2": lambda a, d: _extract_tar(a, d, "r:bz2"),
    "tar.xz": lambda a, d: _extract_tar(a, d, "r:xz"),
}

_CREATORS: dict[str, callable] = {
    "zip": _create_zip,
    "tar.gz": lambda s, o: _create_tar(s, o, "w:gz"),
    "tgz": lambda s, o: _create_tar(s, o, "w:gz"),
    "tar.bz2": lambda s, o: _create_tar(s, o, "w:bz2"),
    "tar.xz": lambda s, o: _create_tar(s, o, "w:xz"),
}

if has_7z():
    _EXTRACTORS["7z"] = _extract_7z
    _CREATORS["7z"] = _create_7z


def _repack(src_fmt: str, dst_fmt: str):
    """Return a converter function that extracts then repacks."""

    def _converter(input_path: Path, output_path: Path) -> None:
        extractor = _EXTRACTORS[src_fmt]
        creator = _CREATORS[dst_fmt]

        with ProgressContext(f"Repacking {input_path.name} -> {output_path.name}"):
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp = Path(tmpdir) / "contents"
                tmp.mkdir()
                extractor(input_path, tmp)
                creator(tmp, output_path)

    return _converter


# Register all cross-archive pairs
_all_fmts = list(_EXTRACTORS.keys() & _CREATORS.keys())
for _src in _all_fmts:
    for _dst in _all_fmts:
        if _src != _dst:
            register_pair(_src, _dst, _repack(_src, _dst))
