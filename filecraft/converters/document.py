"""Document format converters.

Supports: PDF, DOCX, Markdown, HTML, TXT.

Dependencies:
- markdown (Markdown -> HTML)
- python-docx (DOCX read/write)  [optional]
- pdfplumber or PyPDF2 (PDF read) [optional]
- weasyprint or pdfkit (HTML -> PDF) [optional, graceful fallback]
"""

from __future__ import annotations

import html as html_mod
from pathlib import Path

from filecraft.converter import register, register_pair
from filecraft.utils import check_optional_import, ProgressContext

# ---------------------------------------------------------------------------
# Markdown <-> HTML
# ---------------------------------------------------------------------------

_MARKDOWN_AVAILABLE = check_optional_import("markdown")


if _MARKDOWN_AVAILABLE:

    @register("md", "html")
    def md_to_html(input_path: Path, output_path: Path) -> None:
        import markdown as md_lib

        with ProgressContext(f"Converting {input_path.name} -> HTML"):
            text = input_path.read_text(encoding="utf-8")
            body = md_lib.markdown(text, extensions=["tables", "fenced_code", "toc"])
            html_doc = (
                "<!DOCTYPE html>\n<html>\n<head>\n"
                '<meta charset="utf-8">\n'
                f"<title>{input_path.stem}</title>\n"
                "</head>\n<body>\n"
                f"{body}\n"
                "</body>\n</html>\n"
            )
            output_path.write_text(html_doc, encoding="utf-8")


# ---------------------------------------------------------------------------
# HTML -> Markdown (simple regex-based, no extra dep)
# ---------------------------------------------------------------------------

@register("html", "md")
def html_to_md(input_path: Path, output_path: Path) -> None:
    """Minimal HTML -> Markdown conversion.

    Uses ``markdownify`` if available, otherwise a basic tag-strip fallback.
    """
    with ProgressContext(f"Converting {input_path.name} -> Markdown"):
        raw = input_path.read_text(encoding="utf-8")
        if check_optional_import("markdownify"):
            import markdownify
            text = markdownify.markdownify(raw, heading_style="ATX")
        else:
            import re
            text = re.sub(r"<br\s*/?>", "\n", raw)
            text = re.sub(r"<[^>]+>", "", text)
            text = html_mod.unescape(text)
        output_path.write_text(text.strip() + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# TXT conversions (trivial identity / wrappers)
# ---------------------------------------------------------------------------

@register("md", "txt")
def md_to_txt(input_path: Path, output_path: Path) -> None:
    with ProgressContext(f"Converting {input_path.name} -> TXT"):
        output_path.write_text(input_path.read_text(encoding="utf-8"), encoding="utf-8")


@register("txt", "md")
def txt_to_md(input_path: Path, output_path: Path) -> None:
    with ProgressContext(f"Converting {input_path.name} -> Markdown"):
        output_path.write_text(input_path.read_text(encoding="utf-8"), encoding="utf-8")


@register("html", "txt")
def html_to_txt(input_path: Path, output_path: Path) -> None:
    import re

    with ProgressContext(f"Converting {input_path.name} -> TXT"):
        raw = input_path.read_text(encoding="utf-8")
        text = re.sub(r"<br\s*/?>", "\n", raw)
        text = re.sub(r"<[^>]+>", "", text)
        text = html_mod.unescape(text)
        output_path.write_text(text.strip() + "\n", encoding="utf-8")


@register("txt", "html")
def txt_to_html(input_path: Path, output_path: Path) -> None:
    with ProgressContext(f"Converting {input_path.name} -> HTML"):
        text = input_path.read_text(encoding="utf-8")
        escaped = html_mod.escape(text)
        html_doc = (
            "<!DOCTYPE html>\n<html>\n<head>\n"
            '<meta charset="utf-8">\n'
            f"<title>{input_path.stem}</title>\n"
            "</head>\n<body>\n<pre>\n"
            f"{escaped}\n"
            "</pre>\n</body>\n</html>\n"
        )
        output_path.write_text(html_doc, encoding="utf-8")


# ---------------------------------------------------------------------------
# DOCX conversions (require python-docx)
# ---------------------------------------------------------------------------

_DOCX_AVAILABLE = check_optional_import("docx")

if _DOCX_AVAILABLE:

    @register("docx", "txt")
    def docx_to_txt(input_path: Path, output_path: Path) -> None:
        from docx import Document

        with ProgressContext(f"Extracting text from {input_path.name}"):
            doc = Document(str(input_path))
            lines = [p.text for p in doc.paragraphs]
            output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    @register("docx", "md")
    def docx_to_md(input_path: Path, output_path: Path) -> None:
        from docx import Document

        with ProgressContext(f"Converting {input_path.name} -> Markdown"):
            doc = Document(str(input_path))
            parts: list[str] = []
            for para in doc.paragraphs:
                style_name = (para.style.name or "").lower()
                text = para.text
                if "heading 1" in style_name:
                    parts.append(f"# {text}")
                elif "heading 2" in style_name:
                    parts.append(f"## {text}")
                elif "heading 3" in style_name:
                    parts.append(f"### {text}")
                elif "list" in style_name:
                    parts.append(f"- {text}")
                else:
                    parts.append(text)
            output_path.write_text("\n\n".join(parts) + "\n", encoding="utf-8")

    @register("docx", "html")
    def docx_to_html(input_path: Path, output_path: Path) -> None:
        """DOCX -> TXT -> HTML (basic)."""
        from docx import Document

        with ProgressContext(f"Converting {input_path.name} -> HTML"):
            doc = Document(str(input_path))
            body_parts: list[str] = []
            for para in doc.paragraphs:
                escaped = html_mod.escape(para.text)
                style_name = (para.style.name or "").lower()
                if "heading 1" in style_name:
                    body_parts.append(f"<h1>{escaped}</h1>")
                elif "heading 2" in style_name:
                    body_parts.append(f"<h2>{escaped}</h2>")
                elif "heading 3" in style_name:
                    body_parts.append(f"<h3>{escaped}</h3>")
                else:
                    body_parts.append(f"<p>{escaped}</p>")
            html_doc = (
                "<!DOCTYPE html>\n<html>\n<head>\n"
                '<meta charset="utf-8">\n'
                f"<title>{input_path.stem}</title>\n"
                "</head>\n<body>\n"
                + "\n".join(body_parts)
                + "\n</body>\n</html>\n"
            )
            output_path.write_text(html_doc, encoding="utf-8")

    @register("txt", "docx")
    def txt_to_docx(input_path: Path, output_path: Path) -> None:
        from docx import Document

        with ProgressContext(f"Converting {input_path.name} -> DOCX"):
            doc = Document()
            for line in input_path.read_text(encoding="utf-8").splitlines():
                doc.add_paragraph(line)
            doc.save(str(output_path))

    @register("md", "docx")
    def md_to_docx(input_path: Path, output_path: Path) -> None:
        from docx import Document

        with ProgressContext(f"Converting {input_path.name} -> DOCX"):
            doc = Document()
            for line in input_path.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if stripped.startswith("### "):
                    doc.add_heading(stripped[4:], level=3)
                elif stripped.startswith("## "):
                    doc.add_heading(stripped[3:], level=2)
                elif stripped.startswith("# "):
                    doc.add_heading(stripped[2:], level=1)
                elif stripped.startswith("- ") or stripped.startswith("* "):
                    doc.add_paragraph(stripped[2:], style="List Bullet")
                else:
                    doc.add_paragraph(stripped)
            doc.save(str(output_path))

    @register("html", "docx")
    def html_to_docx(input_path: Path, output_path: Path) -> None:
        """HTML -> strip tags -> DOCX."""
        import re
        from docx import Document

        with ProgressContext(f"Converting {input_path.name} -> DOCX"):
            raw = input_path.read_text(encoding="utf-8")
            text = re.sub(r"<br\s*/?>", "\n", raw)
            text = re.sub(r"<[^>]+>", "", text)
            text = html_mod.unescape(text)
            doc = Document()
            for line in text.strip().splitlines():
                doc.add_paragraph(line)
            doc.save(str(output_path))


# ---------------------------------------------------------------------------
# PDF conversions
# ---------------------------------------------------------------------------

_PDFPLUMBER_AVAILABLE = check_optional_import("pdfplumber")
_PYPDF2_AVAILABLE = check_optional_import("PyPDF2")


def _pdf_to_text(input_path: Path) -> str:
    """Extract text from PDF using best available library."""
    if _PDFPLUMBER_AVAILABLE:
        import pdfplumber

        pages: list[str] = []
        with pdfplumber.open(str(input_path)) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    pages.append(text)
        return "\n\n".join(pages)
    elif _PYPDF2_AVAILABLE:
        from PyPDF2 import PdfReader

        reader = PdfReader(str(input_path))
        pages = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                pages.append(text)
        return "\n\n".join(pages)
    else:
        raise ImportError(
            "A PDF reader is required: pip install pdfplumber  (or PyPDF2)"
        )


if _PDFPLUMBER_AVAILABLE or _PYPDF2_AVAILABLE:

    @register("pdf", "txt")
    def pdf_to_txt(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Extracting text from {input_path.name}"):
            text = _pdf_to_text(input_path)
            output_path.write_text(text + "\n", encoding="utf-8")

    @register("pdf", "md")
    def pdf_to_md(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Converting {input_path.name} -> Markdown"):
            text = _pdf_to_text(input_path)
            output_path.write_text(text + "\n", encoding="utf-8")

    @register("pdf", "html")
    def pdf_to_html(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Converting {input_path.name} -> HTML"):
            text = _pdf_to_text(input_path)
            escaped = html_mod.escape(text)
            html_doc = (
                "<!DOCTYPE html>\n<html>\n<head>\n"
                '<meta charset="utf-8">\n'
                f"<title>{input_path.stem}</title>\n"
                "</head>\n<body>\n<pre>\n"
                f"{escaped}\n"
                "</pre>\n</body>\n</html>\n"
            )
            output_path.write_text(html_doc, encoding="utf-8")

    if _DOCX_AVAILABLE:

        @register("pdf", "docx")
        def pdf_to_docx(input_path: Path, output_path: Path) -> None:
            from docx import Document

            with ProgressContext(f"Converting {input_path.name} -> DOCX"):
                text = _pdf_to_text(input_path)
                doc = Document()
                for line in text.splitlines():
                    doc.add_paragraph(line)
                doc.save(str(output_path))


# HTML/TXT/MD -> PDF (requires weasyprint or pdfkit)
_WEASYPRINT_AVAILABLE = check_optional_import("weasyprint")

if _WEASYPRINT_AVAILABLE:

    def _html_str_to_pdf(html_str: str, output_path: Path) -> None:
        from weasyprint import HTML as WPHTML

        WPHTML(string=html_str).write_pdf(str(output_path))

    @register("html", "pdf")
    def html_to_pdf(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Converting {input_path.name} -> PDF"):
            _html_str_to_pdf(input_path.read_text(encoding="utf-8"), output_path)

    @register("txt", "pdf")
    def txt_to_pdf(input_path: Path, output_path: Path) -> None:
        with ProgressContext(f"Converting {input_path.name} -> PDF"):
            text = input_path.read_text(encoding="utf-8")
            html_str = f"<html><body><pre>{html_mod.escape(text)}</pre></body></html>"
            _html_str_to_pdf(html_str, output_path)

    if _MARKDOWN_AVAILABLE:

        @register("md", "pdf")
        def md_to_pdf(input_path: Path, output_path: Path) -> None:
            import markdown as md_lib

            with ProgressContext(f"Converting {input_path.name} -> PDF"):
                body = md_lib.markdown(
                    input_path.read_text(encoding="utf-8"),
                    extensions=["tables", "fenced_code"],
                )
                html_str = f"<html><body>{body}</body></html>"
                _html_str_to_pdf(html_str, output_path)

    if _DOCX_AVAILABLE:

        @register("docx", "pdf")
        def docx_to_pdf(input_path: Path, output_path: Path) -> None:
            from docx import Document

            with ProgressContext(f"Converting {input_path.name} -> PDF"):
                doc = Document(str(input_path))
                parts = [f"<p>{html_mod.escape(p.text)}</p>" for p in doc.paragraphs]
                html_str = f"<html><body>{''.join(parts)}</body></html>"
                _html_str_to_pdf(html_str, output_path)
