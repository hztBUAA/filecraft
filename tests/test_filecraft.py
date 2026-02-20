"""Tests for FileCraft converter registry and core conversions."""

from __future__ import annotations

import json
import csv
import io
import tempfile
from pathlib import Path

import pytest

from filecraft.converter import convert, supported_pairs, can_convert


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def tmp(tmp_path):
    """Shorthand for tmp_path."""
    return tmp_path


# ---------------------------------------------------------------------------
# Registry tests
# ---------------------------------------------------------------------------

class TestRegistry:

    def test_supported_pairs_not_empty(self):
        pairs = supported_pairs()
        assert len(pairs) > 0, "At least some converters should be available"

    def test_can_convert_json_csv(self):
        assert can_convert("json", "csv")

    def test_can_convert_csv_json(self):
        assert can_convert("csv", "json")

    def test_cannot_convert_nonsense(self):
        assert not can_convert("zzzzz", "qqqqq")

    def test_convert_unknown_raises(self, tmp):
        src = tmp / "a.zzzzz"
        src.write_text("hello")
        dst = tmp / "b.qqqqq"
        with pytest.raises(ValueError, match="No converter registered"):
            convert(src, dst)


# ---------------------------------------------------------------------------
# Data conversion tests (always available — stdlib only)
# ---------------------------------------------------------------------------

class TestDataConversions:

    def test_json_to_csv(self, tmp):
        data = [{"name": "Alice", "age": "30"}, {"name": "Bob", "age": "25"}]
        src = tmp / "data.json"
        src.write_text(json.dumps(data))
        dst = tmp / "data.csv"

        convert(src, dst)

        assert dst.exists()
        reader = csv.DictReader(io.StringIO(dst.read_text()))
        rows = list(reader)
        assert len(rows) == 2
        assert rows[0]["name"] == "Alice"

    def test_csv_to_json(self, tmp):
        src = tmp / "data.csv"
        src.write_text("name,age\nAlice,30\nBob,25\n")
        dst = tmp / "data.json"

        convert(src, dst)

        assert dst.exists()
        data = json.loads(dst.read_text())
        assert isinstance(data, list)
        assert len(data) == 2
        assert data[1]["name"] == "Bob"

    def test_json_to_xml(self, tmp):
        src = tmp / "data.json"
        src.write_text(json.dumps({"greeting": "hello", "count": 42}))
        dst = tmp / "data.xml"

        convert(src, dst)

        assert dst.exists()
        content = dst.read_text()
        assert "<greeting>" in content
        assert "hello" in content

    def test_xml_to_json(self, tmp):
        src = tmp / "data.xml"
        src.write_text('<?xml version="1.0"?>\n<root><name>test</name><val>1</val></root>')
        dst = tmp / "data.json"

        convert(src, dst)

        assert dst.exists()
        data = json.loads(dst.read_text())
        assert "root" in data

    def test_csv_to_xml(self, tmp):
        src = tmp / "data.csv"
        src.write_text("a,b\n1,2\n3,4\n")
        dst = tmp / "data.xml"

        convert(src, dst)
        assert dst.exists()
        assert "<rows>" in dst.read_text() or "<item>" in dst.read_text()

    def test_xml_to_csv(self, tmp):
        src = tmp / "data.xml"
        src.write_text(
            '<?xml version="1.0"?>\n<root><item><a>1</a><b>2</b></item>'
            "<item><a>3</a><b>4</b></item></root>"
        )
        dst = tmp / "data.csv"

        convert(src, dst)
        assert dst.exists()


# ---------------------------------------------------------------------------
# Document conversion tests (always available — stdlib only)
# ---------------------------------------------------------------------------

class TestDocumentConversions:

    def test_html_to_txt(self, tmp):
        src = tmp / "page.html"
        src.write_text("<html><body><p>Hello World</p></body></html>")
        dst = tmp / "page.txt"

        convert(src, dst)

        assert dst.exists()
        assert "Hello World" in dst.read_text()

    def test_txt_to_html(self, tmp):
        src = tmp / "note.txt"
        src.write_text("Hello World")
        dst = tmp / "note.html"

        convert(src, dst)

        assert dst.exists()
        content = dst.read_text()
        assert "<html>" in content.lower() or "<!doctype" in content.lower()
        assert "Hello World" in content

    def test_md_to_txt(self, tmp):
        src = tmp / "doc.md"
        src.write_text("# Title\n\nSome **bold** text.\n")
        dst = tmp / "doc.txt"

        convert(src, dst)

        assert dst.exists()
        assert "Title" in dst.read_text()

    def test_txt_to_md(self, tmp):
        src = tmp / "doc.txt"
        src.write_text("Just plain text here.")
        dst = tmp / "doc.md"

        convert(src, dst)

        assert dst.exists()
        assert "Just plain text here." in dst.read_text()

    def test_html_to_md(self, tmp):
        src = tmp / "page.html"
        src.write_text("<h1>Title</h1><p>Content</p>")
        dst = tmp / "page.md"

        convert(src, dst)

        assert dst.exists()
        text = dst.read_text()
        assert "Title" in text
        assert "Content" in text


# ---------------------------------------------------------------------------
# Notebook conversion tests
# ---------------------------------------------------------------------------

class TestNotebookConversions:

    def _make_notebook(self, path: Path) -> None:
        nb = {
            "cells": [
                {
                    "cell_type": "markdown",
                    "source": ["# Hello Notebook\n", "\n", "Some description.\n"],
                    "metadata": {},
                },
                {
                    "cell_type": "code",
                    "source": ["print('hello')\n", "x = 42\n"],
                    "metadata": {},
                    "outputs": [
                        {"output_type": "stream", "text": ["hello\n"]}
                    ],
                    "execution_count": 1,
                },
            ],
            "metadata": {
                "kernelspec": {
                    "display_name": "Python 3",
                    "language": "python",
                    "name": "python3",
                }
            },
            "nbformat": 4,
            "nbformat_minor": 5,
        }
        path.write_text(json.dumps(nb), encoding="utf-8")

    def test_ipynb_to_py(self, tmp):
        src = tmp / "notebook.ipynb"
        self._make_notebook(src)
        dst = tmp / "notebook.py"

        convert(src, dst)

        assert dst.exists()
        content = dst.read_text()
        assert "print('hello')" in content
        assert "x = 42" in content

    def test_ipynb_to_md(self, tmp):
        src = tmp / "notebook.ipynb"
        self._make_notebook(src)
        dst = tmp / "notebook.md"

        convert(src, dst)

        assert dst.exists()
        content = dst.read_text()
        assert "Hello Notebook" in content
        assert "print('hello')" in content
        assert "```python" in content


# ---------------------------------------------------------------------------
# Archive conversion tests
# ---------------------------------------------------------------------------

class TestArchiveConversions:

    def test_zip_to_tar_gz(self, tmp):
        import zipfile

        # Create a zip file with a test file inside
        src = tmp / "test.zip"
        inner = tmp / "content.txt"
        inner.write_text("archive test content")

        with zipfile.ZipFile(str(src), "w") as zf:
            zf.write(str(inner), "content.txt")

        dst = tmp / "test.tar.gz"
        convert(src, dst)

        assert dst.exists()
        assert dst.stat().st_size > 0

    def test_tar_gz_to_zip(self, tmp):
        import tarfile

        src = tmp / "test.tar.gz"
        inner = tmp / "content.txt"
        inner.write_text("archive test content")

        with tarfile.open(str(src), "w:gz") as tf:
            tf.add(str(inner), "content.txt")

        dst = tmp / "test.zip"
        convert(src, dst)

        assert dst.exists()
        import zipfile
        with zipfile.ZipFile(str(dst), "r") as zf:
            assert "content.txt" in zf.namelist()


# ---------------------------------------------------------------------------
# YAML tests (conditional on pyyaml)
# ---------------------------------------------------------------------------

try:
    import yaml
    _HAS_YAML = True
except ImportError:
    _HAS_YAML = False


@pytest.mark.skipif(not _HAS_YAML, reason="pyyaml not installed")
class TestYAMLConversions:

    def test_json_to_yaml(self, tmp):
        src = tmp / "data.json"
        src.write_text(json.dumps({"key": "value", "num": 42}))
        dst = tmp / "data.yaml"

        convert(src, dst)

        assert dst.exists()
        data = yaml.safe_load(dst.read_text())
        assert data["key"] == "value"
        assert data["num"] == 42

    def test_yaml_to_json(self, tmp):
        src = tmp / "data.yaml"
        src.write_text("key: value\nnum: 42\n")
        dst = tmp / "data.json"

        convert(src, dst)

        assert dst.exists()
        data = json.loads(dst.read_text())
        assert data["key"] == "value"


# ---------------------------------------------------------------------------
# Image tests (conditional on Pillow)
# ---------------------------------------------------------------------------

try:
    from PIL import Image
    _HAS_PILLOW = True
except ImportError:
    _HAS_PILLOW = False


@pytest.mark.skipif(not _HAS_PILLOW, reason="Pillow not installed")
class TestImageConversions:

    def _make_png(self, path: Path, size=(100, 100)) -> None:
        img = Image.new("RGBA", size, (255, 0, 0, 255))
        img.save(str(path), format="PNG")

    def test_png_to_jpg(self, tmp):
        src = tmp / "image.png"
        self._make_png(src)
        dst = tmp / "image.jpg"

        convert(src, dst)

        assert dst.exists()
        img = Image.open(str(dst))
        assert img.format == "JPEG"

    def test_png_to_webp(self, tmp):
        src = tmp / "image.png"
        self._make_png(src)
        dst = tmp / "image.webp"

        convert(src, dst)

        assert dst.exists()

    def test_png_to_bmp(self, tmp):
        src = tmp / "image.png"
        self._make_png(src)
        dst = tmp / "image.bmp"

        convert(src, dst)

        assert dst.exists()

    def test_png_to_gif(self, tmp):
        src = tmp / "image.png"
        self._make_png(src)
        dst = tmp / "image.gif"

        convert(src, dst)

        assert dst.exists()

    def test_png_to_ico(self, tmp):
        src = tmp / "image.png"
        self._make_png(src)
        dst = tmp / "image.ico"

        convert(src, dst)

        assert dst.exists()

    def test_jpg_to_png(self, tmp):
        src = tmp / "image.jpg"
        img = Image.new("RGB", (100, 100), (0, 255, 0))
        img.save(str(src), format="JPEG")
        dst = tmp / "image.png"

        convert(src, dst)

        assert dst.exists()
        result = Image.open(str(dst))
        assert result.format == "PNG"

    def test_raster_to_svg(self, tmp):
        src = tmp / "image.png"
        self._make_png(src)
        dst = tmp / "image.svg"

        convert(src, dst)

        assert dst.exists()
        content = dst.read_text()
        assert "<svg" in content
        assert "data:image/png;base64," in content


# ---------------------------------------------------------------------------
# CLI tests
# ---------------------------------------------------------------------------

class TestCLI:

    def test_version(self, capsys):
        from filecraft.cli import main

        with pytest.raises(SystemExit) as exc_info:
            main(["--version"])
        assert exc_info.value.code == 0

    def test_formats(self):
        from filecraft.cli import main

        ret = main(["formats"])
        assert ret == 0

    def test_convert_missing_file(self, capsys):
        from filecraft.cli import main

        ret = main(["convert", "/nonexistent/file.json", "/tmp/out.csv"])
        assert ret == 1

    def test_info_missing_file(self):
        from filecraft.cli import main

        ret = main(["info", "/nonexistent/file.txt"])
        assert ret == 1

    def test_convert_json_to_csv_via_cli(self, tmp):
        from filecraft.cli import main

        src = tmp / "cli_test.json"
        src.write_text(json.dumps([{"a": 1, "b": 2}]))
        dst = tmp / "cli_test.csv"

        ret = main(["convert", str(src), str(dst)])
        assert ret == 0
        assert dst.exists()

    def test_info_command(self, tmp):
        from filecraft.cli import main

        src = tmp / "info_test.json"
        src.write_text('{"hello": "world"}')

        ret = main(["info", str(src)])
        assert ret == 0

    def test_no_command_shows_help(self, capsys):
        from filecraft.cli import main

        ret = main([])
        assert ret == 0
