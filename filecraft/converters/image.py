"""Image format converters.

Supports: PNG, JPG/JPEG, WEBP, GIF, BMP, ICO, AVIF, SVG (rasterise via cairosvg).

All conversions use Pillow. SVG input requires the optional ``cairosvg`` package.
"""

from __future__ import annotations

from pathlib import Path

from filecraft.converter import register, register_pair
from filecraft.utils import check_optional_import, ProgressContext

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_PIL_AVAILABLE = check_optional_import("PIL")

# Canonical names we work with (lowercase, no dot)
_RASTER_FORMATS = ("png", "jpg", "jpeg", "webp", "gif", "bmp", "ico", "avif", "tiff")


def _pil_convert(input_path: Path, output_path: Path) -> None:
    """Generic Pillow-based conversion between raster formats."""
    if not _PIL_AVAILABLE:
        raise ImportError("Pillow is required for image conversions: pip install Pillow")

    from PIL import Image

    dst_fmt = output_path.suffix.lstrip(".").lower()

    with ProgressContext(f"Converting {input_path.name} -> {output_path.name}"):
        img = Image.open(input_path)

        # Handle transparency -> JPEG (no alpha channel)
        if dst_fmt in ("jpg", "jpeg") and img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGB")

        # ICO has size constraints
        if dst_fmt == "ico":
            sizes = [(256, 256)]
            img.save(str(output_path), format="ICO", sizes=sizes)
            return

        # Map our extension names to Pillow format strings
        fmt_map = {
            "jpg": "JPEG",
            "jpeg": "JPEG",
            "avif": "AVIF",
            "tiff": "TIFF",
        }
        pil_fmt = fmt_map.get(dst_fmt, dst_fmt.upper())

        save_kwargs: dict = {}
        if dst_fmt == "webp":
            save_kwargs["quality"] = 90
        elif dst_fmt in ("jpg", "jpeg"):
            save_kwargs["quality"] = 95

        img.save(str(output_path), format=pil_fmt, **save_kwargs)


def _svg_to_raster(input_path: Path, output_path: Path) -> None:
    """Convert SVG to a raster format via cairosvg + Pillow."""
    if not check_optional_import("cairosvg"):
        raise ImportError("cairosvg is required for SVG conversion: pip install cairosvg")

    import cairosvg
    import io

    with ProgressContext(f"Rasterising {input_path.name} -> {output_path.name}"):
        png_data = cairosvg.svg2png(url=str(input_path))

    dst_fmt = output_path.suffix.lstrip(".").lower()
    if dst_fmt == "png":
        output_path.write_bytes(png_data)
    else:
        # Convert the intermediate PNG to the target via Pillow
        from PIL import Image

        img = Image.open(io.BytesIO(png_data))
        if dst_fmt in ("jpg", "jpeg") and img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGB")
        fmt_map = {"jpg": "JPEG", "jpeg": "JPEG", "avif": "AVIF"}
        img.save(str(output_path), format=fmt_map.get(dst_fmt, dst_fmt.upper()))


def _raster_to_svg(input_path: Path, output_path: Path) -> None:
    """Embed a raster image into an SVG wrapper (base64 data URI).

    True raster-to-vector tracing is out of scope; we create a valid SVG
    that faithfully displays the bitmap.
    """
    if not _PIL_AVAILABLE:
        raise ImportError("Pillow is required for image conversions: pip install Pillow")

    import base64
    from PIL import Image

    with ProgressContext(f"Wrapping {input_path.name} -> SVG"):
        img = Image.open(input_path)
        w, h = img.size
        data = base64.b64encode(input_path.read_bytes()).decode()
        mime = {
            "png": "image/png",
            "jpg": "image/jpeg",
            "jpeg": "image/jpeg",
            "gif": "image/gif",
            "webp": "image/webp",
            "bmp": "image/bmp",
        }.get(input_path.suffix.lstrip(".").lower(), "application/octet-stream")

        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n'
            f'  <image href="data:{mime};base64,{data}" '
            f'width="{w}" height="{h}"/>\n'
            f"</svg>\n"
        )
        output_path.write_text(svg, encoding="utf-8")


# ---------------------------------------------------------------------------
# Registration — raster ↔ raster (all pairs)
# ---------------------------------------------------------------------------

if _PIL_AVAILABLE:
    for _src in _RASTER_FORMATS:
        for _dst in _RASTER_FORMATS:
            if _src == _dst:
                continue
            # Skip jpeg <-> jpg (same thing)
            if {_src, _dst} == {"jpg", "jpeg"}:
                continue
            register_pair(_src, _dst, _pil_convert)

    # SVG -> raster
    for _dst in _RASTER_FORMATS:
        register_pair("svg", _dst, _svg_to_raster)

    # Raster -> SVG (embed)
    for _src in _RASTER_FORMATS:
        register_pair(_src, "svg", _raster_to_svg)
