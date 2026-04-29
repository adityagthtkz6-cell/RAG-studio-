"""File-type parsers — extract plain text from PDF, DOCX, XLSX, CSV.

Each parser takes raw bytes and returns a single plain-text string.
The ingest pipeline is agnostic to file type; it only sees text.

Why a separate module:
  Keeps format-specific dependencies isolated. If we add PPTX or HTML
  support later, this is the only file that changes.
"""

from __future__ import annotations

import io
import csv as _csv


SUPPORTED_TYPES = {
    "application/pdf":                                         "pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":       "xlsx",
    "application/vnd.ms-excel":                               "xlsx",
    "text/csv":                                               "csv",
    "application/csv":                                        "csv",
    "application/octet-stream":                               "unknown",  # resolved by extension
}

EXTENSION_MAP = {
    ".pdf":  "pdf",
    ".docx": "docx",
    ".xlsx": "xlsx",
    ".xls":  "xlsx",
    ".csv":  "csv",
}


def detect_type(filename: str, content_type: str) -> str:
    """Return a normalised format string: 'pdf' | 'docx' | 'xlsx' | 'csv'."""
    import os
    ext = os.path.splitext(filename)[-1].lower()
    if ext in EXTENSION_MAP:
        return EXTENSION_MAP[ext]
    resolved = SUPPORTED_TYPES.get(content_type, "unknown")
    if resolved == "unknown":
        raise ValueError(f"Unsupported file type: {content_type} / {ext}")
    return resolved


def extract_text(raw: bytes, fmt: str) -> str:
    """Dispatch to the correct parser and return extracted plain text."""
    if fmt == "pdf":
        return _parse_pdf(raw)
    if fmt == "docx":
        return _parse_docx(raw)
    if fmt == "xlsx":
        return _parse_xlsx(raw)
    if fmt == "csv":
        return _parse_csv(raw)
    raise ValueError(f"No parser for format: {fmt}")


def _parse_pdf(raw: bytes) -> str:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(raw))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n\n".join(p.strip() for p in pages if p.strip())


def _parse_docx(raw: bytes) -> str:
    from docx import Document
    doc = Document(io.BytesIO(raw))
    parts: list[str] = []

    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            # Preserve heading hierarchy with markdown-like markers
            style = para.style.name if para.style else ""
            if "Heading 1" in style:
                parts.append(f"# {text}")
            elif "Heading 2" in style:
                parts.append(f"## {text}")
            elif "Heading 3" in style:
                parts.append(f"### {text}")
            else:
                parts.append(text)

    # Also extract table text (each cell as a sentence)
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_text:
                parts.append(row_text)

    return "\n\n".join(parts)


def _parse_xlsx(raw: bytes) -> str:
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    parts: list[str] = []

    for sheet in wb.worksheets:
        parts.append(f"## Sheet: {sheet.title}")
        rows_text: list[str] = []
        for row in sheet.iter_rows(values_only=True):
            cells = [str(c) for c in row if c is not None and str(c).strip()]
            if cells:
                rows_text.append(" | ".join(cells))
        if rows_text:
            parts.append("\n".join(rows_text))

    return "\n\n".join(parts)


def _parse_csv(raw: bytes) -> str:
    # Try UTF-8 then fall back to latin-1
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")

    reader = _csv.reader(io.StringIO(text))
    rows = [" | ".join(cell.strip() for cell in row if cell.strip()) for row in reader]
    return "\n".join(r for r in rows if r)
