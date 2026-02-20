"""Data format converters.

Supports: JSON, YAML, TOML, CSV, XML, Excel (XLSX).
"""

from __future__ import annotations

import csv
import json
import xml.etree.ElementTree as ET
from io import StringIO
from pathlib import Path
from typing import Any

from filecraft.converter import register, register_pair
from filecraft.utils import check_optional_import, ProgressContext

# ---------------------------------------------------------------------------
# Dependency availability
# ---------------------------------------------------------------------------

_YAML_AVAILABLE = check_optional_import("yaml")
_TOML_AVAILABLE = check_optional_import("tomli") or check_optional_import("toml")
_TOMLI_W_AVAILABLE = check_optional_import("tomli_w") or check_optional_import("toml")
_OPENPYXL_AVAILABLE = check_optional_import("openpyxl")


def _load_yaml(text: str) -> Any:
    import yaml
    return yaml.safe_load(text)


def _dump_yaml(obj: Any) -> str:
    import yaml
    return yaml.dump(obj, default_flow_style=False, allow_unicode=True, sort_keys=False)


def _load_toml(text: str) -> dict:
    try:
        import tomli
        return tomli.loads(text)
    except ImportError:
        import toml
        return toml.loads(text)


def _dump_toml(obj: dict) -> str:
    try:
        import tomli_w
        return tomli_w.dumps(obj)
    except ImportError:
        import toml
        return toml.dumps(obj)


def _load_csv(text: str) -> list[dict]:
    reader = csv.DictReader(StringIO(text))
    return list(reader)


def _dump_csv(rows: list[dict]) -> str:
    if not rows:
        return ""
    buf = StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def _dict_to_xml(data: Any, root_tag: str = "root") -> str:
    """Convert a dict/list structure to XML string."""

    def _build(parent: ET.Element, obj: Any) -> None:
        if isinstance(obj, dict):
            for key, val in obj.items():
                child = ET.SubElement(parent, str(key))
                _build(child, val)
        elif isinstance(obj, list):
            for item in obj:
                child = ET.SubElement(parent, "item")
                _build(child, item)
        else:
            parent.text = str(obj) if obj is not None else ""

    root = ET.Element(root_tag)
    _build(root, data)
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode", xml_declaration=True) + "\n"


def _xml_to_dict(text: str) -> Any:
    """Parse XML into nested dicts/lists (best-effort)."""

    def _parse(el: ET.Element) -> Any:
        children = list(el)
        if not children:
            return el.text or ""
        # Check if all children share the same tag -> treat as list
        tags = [c.tag for c in children]
        if len(set(tags)) == 1 and len(tags) > 1:
            return [_parse(c) for c in children]
        return {c.tag: _parse(c) for c in children}

    root = ET.fromstring(text)
    return {root.tag: _parse(root)}


# ---------------------------------------------------------------------------
# JSON <-> *
# ---------------------------------------------------------------------------

# JSON <-> YAML
if _YAML_AVAILABLE:

    @register("json", "yaml")
    def json_to_yaml(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Converting {input_path.name} -> YAML"):
            data = json.loads(input_path.read_text(encoding="utf-8"))
            output_path.write_text(_dump_yaml(data), encoding="utf-8")

    @register("yaml", "json")
    def yaml_to_json(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Converting {input_path.name} -> JSON"):
            data = _load_yaml(input_path.read_text(encoding="utf-8"))
            output_path.write_text(
                json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )

# Also register .yml as an alias for yaml
if _YAML_AVAILABLE:
    register_pair("json", "yml", json_to_yaml)
    register_pair("yml", "json", yaml_to_json)
    register_pair("yml", "yaml", lambda i, o: o.write_text(i.read_text(encoding="utf-8"), encoding="utf-8"))
    register_pair("yaml", "yml", lambda i, o: o.write_text(i.read_text(encoding="utf-8"), encoding="utf-8"))


# JSON <-> TOML
if _TOML_AVAILABLE and _TOMLI_W_AVAILABLE:

    @register("json", "toml")
    def json_to_toml(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Converting {input_path.name} -> TOML"):
            data = json.loads(input_path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                data = {"data": data}
            output_path.write_text(_dump_toml(data), encoding="utf-8")

    @register("toml", "json")
    def toml_to_json(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Converting {input_path.name} -> JSON"):
            data = _load_toml(input_path.read_text(encoding="utf-8"))
            output_path.write_text(
                json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )

# JSON <-> CSV
@register("json", "csv")
def json_to_csv(input_path: Path, output_path: Path) -> None:
    with ProgressContext(f"Converting {input_path.name} -> CSV"):
        data = json.loads(input_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data = [data]
        if not isinstance(data, list) or not data:
            raise ValueError("JSON must be an array of objects for CSV conversion")
        # Flatten: ensure all values are scalars
        rows = [{k: str(v) if not isinstance(v, (str, int, float)) else v for k, v in row.items()} for row in data]
        output_path.write_text(_dump_csv(rows), encoding="utf-8")


@register("csv", "json")
def csv_to_json(input_path: Path, output_path: Path) -> None:
    with ProgressContext(f"Converting {input_path.name} -> JSON"):
        rows = _load_csv(input_path.read_text(encoding="utf-8"))
        output_path.write_text(
            json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )


# JSON <-> XML
@register("json", "xml")
def json_to_xml(input_path: Path, output_path: Path) -> None:
    with ProgressContext(f"Converting {input_path.name} -> XML"):
        data = json.loads(input_path.read_text(encoding="utf-8"))
        output_path.write_text(_dict_to_xml(data), encoding="utf-8")


@register("xml", "json")
def xml_to_json(input_path: Path, output_path: Path) -> None:
    with ProgressContext(f"Converting {input_path.name} -> JSON"):
        data = _xml_to_dict(input_path.read_text(encoding="utf-8"))
        output_path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )


# ---------------------------------------------------------------------------
# YAML <-> TOML, YAML <-> CSV, YAML <-> XML (via JSON intermediary in-memory)
# ---------------------------------------------------------------------------

if _YAML_AVAILABLE and _TOML_AVAILABLE and _TOMLI_W_AVAILABLE:

    @register("yaml", "toml")
    def yaml_to_toml(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Converting {input_path.name} -> TOML"):
            data = _load_yaml(input_path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                data = {"data": data}
            output_path.write_text(_dump_toml(data), encoding="utf-8")

    @register("toml", "yaml")
    def toml_to_yaml(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Converting {input_path.name} -> YAML"):
            data = _load_toml(input_path.read_text(encoding="utf-8"))
            output_path.write_text(_dump_yaml(data), encoding="utf-8")

if _YAML_AVAILABLE:

    @register("yaml", "csv")
    def yaml_to_csv(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Converting {input_path.name} -> CSV"):
            data = _load_yaml(input_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data = [data]
            rows = [{k: str(v) for k, v in row.items()} for row in data]
            output_path.write_text(_dump_csv(rows), encoding="utf-8")

    @register("csv", "yaml")
    def csv_to_yaml(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Converting {input_path.name} -> YAML"):
            rows = _load_csv(input_path.read_text(encoding="utf-8"))
            output_path.write_text(_dump_yaml(rows), encoding="utf-8")

    @register("yaml", "xml")
    def yaml_to_xml(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Converting {input_path.name} -> XML"):
            data = _load_yaml(input_path.read_text(encoding="utf-8"))
            output_path.write_text(_dict_to_xml(data), encoding="utf-8")

    @register("xml", "yaml")
    def xml_to_yaml(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Converting {input_path.name} -> YAML"):
            data = _xml_to_dict(input_path.read_text(encoding="utf-8"))
            output_path.write_text(_dump_yaml(data), encoding="utf-8")


# TOML <-> CSV, TOML <-> XML
if _TOML_AVAILABLE and _TOMLI_W_AVAILABLE:

    @register("toml", "csv")
    def toml_to_csv(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Converting {input_path.name} -> CSV"):
            data = _load_toml(input_path.read_text(encoding="utf-8"))
            # Flatten top-level keys into a single row
            flat = {k: str(v) for k, v in data.items()}
            output_path.write_text(_dump_csv([flat]), encoding="utf-8")

    @register("csv", "toml")
    def csv_to_toml(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Converting {input_path.name} -> TOML"):
            rows = _load_csv(input_path.read_text(encoding="utf-8"))
            output_path.write_text(_dump_toml({"rows": rows}), encoding="utf-8")

    @register("toml", "xml")
    def toml_to_xml(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Converting {input_path.name} -> XML"):
            data = _load_toml(input_path.read_text(encoding="utf-8"))
            output_path.write_text(_dict_to_xml(data), encoding="utf-8")

    @register("xml", "toml")
    def xml_to_toml(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Converting {input_path.name} -> TOML"):
            data = _xml_to_dict(input_path.read_text(encoding="utf-8"))
            output_path.write_text(_dump_toml(data), encoding="utf-8")


# CSV <-> XML (always available — stdlib only)
@register("csv", "xml")
def csv_to_xml(input_path: Path, output_path: Path) -> None:
    with ProgressContext(f"Converting {input_path.name} -> XML"):
        rows = _load_csv(input_path.read_text(encoding="utf-8"))
        output_path.write_text(_dict_to_xml({"rows": rows}), encoding="utf-8")


@register("xml", "csv")
def xml_to_csv(input_path: Path, output_path: Path) -> None:
    with ProgressContext(f"Converting {input_path.name} -> CSV"):
        data = _xml_to_dict(input_path.read_text(encoding="utf-8"))
        # Best-effort: find the first list-like structure
        def _find_rows(obj: Any) -> list[dict]:
            if isinstance(obj, list):
                return [r for r in obj if isinstance(r, dict)]
            if isinstance(obj, dict):
                for v in obj.values():
                    found = _find_rows(v)
                    if found:
                        return found
            return []

        rows = _find_rows(data)
        if not rows:
            # Single-record fallback
            flat = {}
            def _flatten(d: Any, prefix: str = "") -> None:
                if isinstance(d, dict):
                    for k, v in d.items():
                        _flatten(v, f"{prefix}{k}.")
                else:
                    flat[prefix.rstrip(".")] = str(d)
            _flatten(data)
            rows = [flat]
        output_path.write_text(_dump_csv(rows), encoding="utf-8")


# ---------------------------------------------------------------------------
# Excel (XLSX) conversions (require openpyxl)
# ---------------------------------------------------------------------------

if _OPENPYXL_AVAILABLE:

    @register("xlsx", "csv")
    def xlsx_to_csv(input_path: Path, output_path: Path) -> None:
        from openpyxl import load_workbook

        with ProgressContext(f"Converting {input_path.name} -> CSV"):
            wb = load_workbook(str(input_path), read_only=True, data_only=True)
            ws = wb.active
            buf = StringIO()
            writer = csv.writer(buf)
            for row in ws.iter_rows(values_only=True):
                writer.writerow([c if c is not None else "" for c in row])
            output_path.write_text(buf.getvalue(), encoding="utf-8")

    @register("csv", "xlsx")
    def csv_to_xlsx(input_path: Path, output_path: Path) -> None:
        from openpyxl import Workbook

        with ProgressContext(f"Converting {input_path.name} -> XLSX"):
            wb = Workbook()
            ws = wb.active
            reader = csv.reader(StringIO(input_path.read_text(encoding="utf-8")))
            for row in reader:
                ws.append(row)
            wb.save(str(output_path))

    @register("xlsx", "json")
    def xlsx_to_json(input_path: Path, output_path: Path) -> None:
        from openpyxl import load_workbook

        with ProgressContext(f"Converting {input_path.name} -> JSON"):
            wb = load_workbook(str(input_path), read_only=True, data_only=True)
            ws = wb.active
            rows_iter = ws.iter_rows(values_only=True)
            headers = [str(c) if c else f"col_{i}" for i, c in enumerate(next(rows_iter))]
            data = []
            for row in rows_iter:
                data.append({h: (v if v is not None else "") for h, v in zip(headers, row)})
            output_path.write_text(
                json.dumps(data, indent=2, ensure_ascii=False, default=str) + "\n",
                encoding="utf-8",
            )

    @register("json", "xlsx")
    def json_to_xlsx(input_path: Path, output_path: Path) -> None:
        from openpyxl import Workbook

        with ProgressContext(f"Converting {input_path.name} -> XLSX"):
            data = json.loads(input_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data = [data]
            wb = Workbook()
            ws = wb.active
            if data:
                headers = list(data[0].keys())
                ws.append(headers)
                for row in data:
                    ws.append([row.get(h, "") for h in headers])
            wb.save(str(output_path))

    if _YAML_AVAILABLE:

        @register("xlsx", "yaml")
        def xlsx_to_yaml(input_path: Path, output_path: Path) -> None:
            from openpyxl import load_workbook

            with ProgressContext(f"Converting {input_path.name} -> YAML"):
                wb = load_workbook(str(input_path), read_only=True, data_only=True)
                ws = wb.active
                rows_iter = ws.iter_rows(values_only=True)
                headers = [str(c) if c else f"col_{i}" for i, c in enumerate(next(rows_iter))]
                data = []
                for row in rows_iter:
                    data.append({h: (v if v is not None else "") for h, v in zip(headers, row)})
                output_path.write_text(_dump_yaml(data), encoding="utf-8")

        @register("yaml", "xlsx")
        def yaml_to_xlsx(input_path: Path, output_path: Path) -> None:
            from openpyxl import Workbook

            with ProgressContext(f"Converting {input_path.name} -> XLSX"):
                data = _load_yaml(input_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    data = [data]
                wb = Workbook()
                ws = wb.active
                if data and isinstance(data[0], dict):
                    headers = list(data[0].keys())
                    ws.append(headers)
                    for row in data:
                        ws.append([row.get(h, "") for h in headers])
                wb.save(str(output_path))
