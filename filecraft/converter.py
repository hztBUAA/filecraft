"""Converter registry and dispatch engine.

Every converter module registers its supported conversion pairs via the
``register`` decorator. The ``convert`` function looks up the right handler
and delegates.
"""

from __future__ import annotations

import importlib
import pkgutil
from pathlib import Path
from typing import Callable, Optional

from filecraft.utils import detect_format, ensure_parent_dir

# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

# Mapping of (src_fmt, dst_fmt) -> converter callable
_REGISTRY: dict[tuple[str, str], Callable[[Path, Path], None]] = {}

# Track which converter modules are loaded
_LOADED_MODULES: set[str] = set()


def register(src: str | list[str], dst: str | list[str]):
    """Decorator to register a converter function for one or more format pairs.

    Usage::

        @register("png", "jpg")
        def png_to_jpg(input_path, output_path):
            ...

        @register(["json", "yaml"], ["yaml", "json"])
        def data_swap(input_path, output_path):
            ...

    When *src* and *dst* are both lists they must be the same length and are
    zipped pair-wise (not a cartesian product).
    """

    def decorator(fn: Callable[[Path, Path], None]):
        srcs = [src] if isinstance(src, str) else src
        dsts = [dst] if isinstance(dst, str) else dst
        if len(srcs) != len(dsts):
            raise ValueError(
                f"register: src ({len(srcs)}) and dst ({len(dsts)}) lists must match"
            )
        for s, d in zip(srcs, dsts):
            _REGISTRY[(s.lower(), d.lower())] = fn
        return fn

    return decorator


def register_pair(src: str, dst: str, fn: Callable[[Path, Path], None]) -> None:
    """Imperatively register a single conversion pair."""
    _REGISTRY[(src.lower(), dst.lower())] = fn


def _load_builtin_converters() -> None:
    """Auto-discover and import all modules under filecraft.converters."""
    if _LOADED_MODULES:
        return  # already loaded
    import filecraft.converters as pkg

    for importer, modname, ispkg in pkgutil.iter_modules(pkg.__path__):
        full = f"filecraft.converters.{modname}"
        if full not in _LOADED_MODULES:
            try:
                importlib.import_module(full)
            except ImportError:
                pass  # graceful degradation — skip if deps missing
            _LOADED_MODULES.add(full)


def load_plugin(module_path: str) -> None:
    """Load an external plugin module by dotted path.

    The module should use ``@register`` or ``register_pair`` at import time.
    """
    importlib.import_module(module_path)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def convert(input_path: Path, output_path: Path, *, src_fmt: Optional[str] = None, dst_fmt: Optional[str] = None) -> None:
    """Convert *input_path* to *output_path*.

    Format is auto-detected from extensions unless overridden.
    """
    _load_builtin_converters()

    src = (src_fmt or detect_format(input_path)).lower()
    dst = (dst_fmt or detect_format(output_path)).lower()

    handler = _REGISTRY.get((src, dst))
    if handler is None:
        raise ValueError(
            f"No converter registered for {src!r} -> {dst!r}. "
            f"Run 'filecraft formats' to see supported conversions."
        )

    ensure_parent_dir(output_path)
    handler(input_path, output_path)


def supported_pairs() -> list[tuple[str, str]]:
    """Return a sorted list of all registered (src, dst) pairs."""
    _load_builtin_converters()
    return sorted(_REGISTRY.keys())


def can_convert(src: str, dst: str) -> bool:
    """Check whether a conversion pair is available."""
    _load_builtin_converters()
    return (src.lower(), dst.lower()) in _REGISTRY
