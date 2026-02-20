"""Jupyter notebook converters.

Supports: .ipynb -> .py, .ipynb -> .md

No external dependency required — Jupyter notebooks are plain JSON files.
"""

from __future__ import annotations

import json
from pathlib import Path

from filecraft.converter import register
from filecraft.utils import ProgressContext


@register("ipynb", "py")
def ipynb_to_python(input_path: Path, output_path: Path) -> None:
    """Extract code cells from a Jupyter notebook into a Python script."""
    with ProgressContext(f"Converting {input_path.name} -> Python"):
        nb = json.loads(input_path.read_text(encoding="utf-8"))
        cells = nb.get("cells", [])
        parts: list[str] = []
        parts.append("# -*- coding: utf-8 -*-")
        parts.append(f'"""Converted from {input_path.name}"""')
        parts.append("")

        for cell in cells:
            cell_type = cell.get("cell_type", "")
            source = "".join(cell.get("source", []))

            if cell_type == "markdown":
                # Add markdown cells as block comments
                for line in source.splitlines():
                    parts.append(f"# {line}")
                parts.append("")
            elif cell_type == "code":
                parts.append(source)
                parts.append("")

        output_path.write_text("\n".join(parts) + "\n", encoding="utf-8")


@register("ipynb", "md")
def ipynb_to_markdown(input_path: Path, output_path: Path) -> None:
    """Convert a Jupyter notebook into a Markdown document."""
    with ProgressContext(f"Converting {input_path.name} -> Markdown"):
        nb = json.loads(input_path.read_text(encoding="utf-8"))
        cells = nb.get("cells", [])

        kernel_info = nb.get("metadata", {}).get("kernelspec", {})
        language = kernel_info.get("language", "python")

        parts: list[str] = []
        parts.append(f"# {input_path.stem}")
        parts.append("")

        for cell in cells:
            cell_type = cell.get("cell_type", "")
            source = "".join(cell.get("source", []))

            if cell_type == "markdown":
                parts.append(source)
                parts.append("")
            elif cell_type == "code":
                parts.append(f"```{language}")
                parts.append(source)
                parts.append("```")
                parts.append("")
                # Include text outputs if present
                outputs = cell.get("outputs", [])
                text_outputs = []
                for out in outputs:
                    if "text" in out:
                        text_outputs.extend(out["text"])
                    elif out.get("output_type") == "execute_result":
                        data = out.get("data", {})
                        if "text/plain" in data:
                            text_outputs.extend(data["text/plain"])
                if text_outputs:
                    parts.append("**Output:**")
                    parts.append("```")
                    parts.append("".join(text_outputs).rstrip())
                    parts.append("```")
                    parts.append("")
            elif cell_type == "raw":
                parts.append("```")
                parts.append(source)
                parts.append("```")
                parts.append("")

        output_path.write_text("\n".join(parts) + "\n", encoding="utf-8")
