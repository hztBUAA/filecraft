"""FileCraft CLI — the command-line interface.

Commands:
  convert  - Convert a single file
  batch    - Batch convert multiple files
  info     - Show file metadata
  formats  - List all supported conversion pairs
"""

from __future__ import annotations

import argparse
import glob as glob_mod
import sys
from pathlib import Path

from filecraft import __version__
from filecraft.converter import convert, supported_pairs, can_convert, load_plugin
from filecraft.utils import detect_format, file_metadata, ProgressContext


# ---------------------------------------------------------------------------
# Rich helpers (graceful fallback)
# ---------------------------------------------------------------------------

def _try_rich_print(text: str) -> None:
    try:
        from rich import print as rprint
        rprint(text)
    except ImportError:
        print(text)


def _print_table(headers: list[str], rows: list[list[str]]) -> None:
    """Print a table using Rich if available, otherwise plain text."""
    try:
        from rich.table import Table
        from rich.console import Console

        console = Console()
        table = Table(show_header=True, header_style="bold cyan")
        for h in headers:
            table.add_column(h)
        for row in rows:
            table.add_row(*row)
        console.print(table)
    except ImportError:
        # Plain-text fallback
        col_widths = [len(h) for h in headers]
        for row in rows:
            for i, cell in enumerate(row):
                col_widths[i] = max(col_widths[i], len(cell))
        fmt = "  ".join(f"{{:<{w}}}" for w in col_widths)
        print(fmt.format(*headers))
        print(fmt.format(*("-" * w for w in col_widths)))
        for row in rows:
            print(fmt.format(*row))


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_convert(args: argparse.Namespace) -> int:
    """Handle the ``convert`` subcommand."""
    input_path = Path(args.input)
    output_path = Path(args.output)

    if not input_path.exists():
        _try_rich_print(f"[red]Error:[/red] Input file not found: {input_path}")
        return 1

    # Load optional plugins
    for plugin in args.plugin or []:
        try:
            load_plugin(plugin)
        except ImportError as exc:
            _try_rich_print(f"[yellow]Warning:[/yellow] Could not load plugin {plugin!r}: {exc}")

    try:
        convert(input_path, output_path)
        size = output_path.stat().st_size
        _try_rich_print(
            f"[green]Success:[/green] {input_path.name} -> {output_path.name} "
            f"({size:,} bytes)"
        )
        return 0
    except ValueError as exc:
        _try_rich_print(f"[red]Error:[/red] {exc}")
        return 1
    except ImportError as exc:
        _try_rich_print(f"[red]Missing dependency:[/red] {exc}")
        return 1
    except Exception as exc:
        _try_rich_print(f"[red]Conversion failed:[/red] {exc}")
        return 1


def cmd_batch(args: argparse.Namespace) -> int:
    """Handle the ``batch`` subcommand."""
    target_fmt = args.to.lstrip(".")
    output_dir = Path(args.output_dir) if args.output_dir else None

    # Expand globs
    files: list[Path] = []
    for pattern in args.files:
        matched = glob_mod.glob(pattern, recursive=True)
        files.extend(Path(m) for m in matched if Path(m).is_file())

    if not files:
        _try_rich_print("[yellow]No files matched the given patterns.[/yellow]")
        return 1

    # Load optional plugins
    for plugin in args.plugin or []:
        try:
            load_plugin(plugin)
        except ImportError:
            pass

    success = 0
    failed = 0

    with ProgressContext("Batch converting", total=len(files)) as prog:
        for fpath in files:
            src_fmt = detect_format(fpath)
            if not can_convert(src_fmt, target_fmt):
                _try_rich_print(
                    f"[yellow]Skip:[/yellow] {fpath.name} ({src_fmt} -> {target_fmt} not supported)"
                )
                failed += 1
                prog.advance()
                continue

            if output_dir:
                out = output_dir / f"{fpath.stem}.{target_fmt}"
                output_dir.mkdir(parents=True, exist_ok=True)
            else:
                out = fpath.with_suffix(f".{target_fmt}")

            try:
                convert(fpath, out)
                success += 1
            except Exception as exc:
                _try_rich_print(f"[red]Failed:[/red] {fpath.name}: {exc}")
                failed += 1
            prog.advance()

    _try_rich_print(f"\n[green]Done:[/green] {success} converted, {failed} failed.")
    return 0 if failed == 0 else 1


def cmd_info(args: argparse.Namespace) -> int:
    """Handle the ``info`` subcommand."""
    fpath = Path(args.file)
    if not fpath.exists():
        _try_rich_print(f"[red]Error:[/red] File not found: {fpath}")
        return 1

    meta = file_metadata(fpath)
    _print_table(
        ["Property", "Value"],
        [
            ["Name", meta["name"]],
            ["Path", meta["path"]],
            ["Size", meta["size"]],
            ["Format", meta["format"]],
            ["MIME type", meta["mime_type"]],
        ],
    )

    # Show what this file can be converted to
    fmt = meta["format"]
    from filecraft.converter import _REGISTRY, _load_builtin_converters

    _load_builtin_converters()
    targets = sorted({dst for (src, dst) in _REGISTRY if src == fmt})
    if targets:
        _try_rich_print(f"\n[cyan]Can convert to:[/cyan] {', '.join(targets)}")
    else:
        _try_rich_print(f"\n[yellow]No registered conversions from {fmt!r}.[/yellow]")

    return 0


def cmd_formats(args: argparse.Namespace) -> int:
    """Handle the ``formats`` subcommand."""
    pairs = supported_pairs()
    if not pairs:
        _try_rich_print("[yellow]No converters available. Install optional dependencies.[/yellow]")
        return 0

    # Group by source format
    from collections import defaultdict

    by_src: dict[str, list[str]] = defaultdict(list)
    for src, dst in pairs:
        by_src[src].append(dst)

    rows = []
    for src in sorted(by_src):
        targets = ", ".join(sorted(by_src[src]))
        rows.append([src, targets])

    _print_table(["Source Format", "Converts To"], rows)
    _try_rich_print(f"\n[cyan]Total:[/cyan] {len(pairs)} conversion pairs available.")
    return 0


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="filecraft",
        description="FileCraft - Convert anything. Locally. Privately.",
    )
    parser.add_argument(
        "-V", "--version",
        action="version",
        version=f"filecraft {__version__}",
    )
    sub = parser.add_subparsers(dest="command")

    # --- convert ---
    p_convert = sub.add_parser("convert", help="Convert a single file")
    p_convert.add_argument("input", help="Input file path")
    p_convert.add_argument("output", help="Output file path")
    p_convert.add_argument(
        "--plugin", action="append", help="Load a plugin module (dotted path)"
    )

    # --- batch ---
    p_batch = sub.add_parser("batch", help="Batch convert files")
    p_batch.add_argument("files", nargs="+", help="Input file(s) or glob patterns")
    p_batch.add_argument("--to", required=True, help="Target format (e.g. webp, pdf)")
    p_batch.add_argument(
        "-o", "--output-dir", help="Output directory (default: same as source)"
    )
    p_batch.add_argument(
        "--plugin", action="append", help="Load a plugin module (dotted path)"
    )

    # --- info ---
    p_info = sub.add_parser("info", help="Show file metadata and available conversions")
    p_info.add_argument("file", help="File to inspect")

    # --- formats ---
    sub.add_parser("formats", help="List all supported conversion pairs")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    handlers = {
        "convert": cmd_convert,
        "batch": cmd_batch,
        "info": cmd_info,
        "formats": cmd_formats,
    }

    return handlers[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
