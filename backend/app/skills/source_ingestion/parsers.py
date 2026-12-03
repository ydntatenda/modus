"""Deterministic parsers for file sources that need no model.

Each parser takes a path and returns `ParsedText`: the text extraction
reads, plus a small metadata dictionary. None of them call a model. They
are sync and pure apart from reading the file, so they are cheap to test
with small generated files and run in a worker thread from the skill.

Output is shaped for the extractor, not for display: tables become
pipe-separated rows under their headers, emails become a header block
and a body, and very long inputs are cut with a note saying so rather
than silently truncated.
"""
from __future__ import annotations

import csv
import email
import io
import mailbox
import re
from email import policy
from email.message import EmailMessage
from email.utils import getaddresses, parseaddr
from html.parser import HTMLParser
from pathlib import Path

from pydantic import BaseModel, Field

MAX_TABLE_ROWS = 200
MAX_EMAILS = 200
MAX_CHARS = 200_000


class ParsedText(BaseModel):
    text: str
    meta: dict = Field(default_factory=dict)


def _cap(text: str) -> tuple[str, bool]:
    if len(text) <= MAX_CHARS:
        return text, False
    return text[:MAX_CHARS] + "\n[truncated: the rest of this source was not read]", True


def _read_text_file(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


# -- plain text and markdown -------------------------------------------------


def parse_text(path: Path) -> ParsedText:
    text, truncated = _cap(_read_text_file(path).replace("\r\n", "\n").strip())
    return ParsedText(text=text, meta={"char_count": len(text), "truncated": truncated})


# -- html --------------------------------------------------------------------


class _TextExtractor(HTMLParser):
    """Collects visible text, keeping block structure as line breaks."""

    _SKIP = {"script", "style", "noscript", "template", "svg", "head", "title"}
    _BLOCK = {
        "p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6",
        "section", "article", "header", "footer", "table", "ul", "ol", "dt", "dd",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title: str | None = None
        self._skip_depth = 0
        self._in_title = False

    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: ANN001
        if tag == "title":
            self._in_title = True
        if tag in self._SKIP:
            self._skip_depth += 1
        elif tag in self._BLOCK:
            self.parts.append("\n")
        if tag == "li":
            self.parts.append("- ")
        if tag in {"td", "th"}:
            self.parts.append(" | ")

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        if tag in self._SKIP and self._skip_depth:
            self._skip_depth -= 1
        elif tag in self._BLOCK:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._in_title and self.title is None and data.strip():
            self.title = data.strip()
        if self._skip_depth:
            return
        self.parts.append(data)


def html_to_text(html: str) -> tuple[str, str | None]:
    """Return (visible text, page title) for an HTML string."""
    parser = _TextExtractor()
    parser.feed(html)
    parser.close()
    joined = "".join(parser.parts)
    lines = [re.sub(r"[ \t\u00a0]+", " ", line).strip(" |") for line in joined.split("\n")]
    text = "\n".join(line for line in lines if line.strip())
    return text, parser.title


def parse_html(path: Path) -> ParsedText:
    text, title = html_to_text(_read_text_file(path))
    text, truncated = _cap(text)
    return ParsedText(
        text=text, meta={"char_count": len(text), "title": title, "truncated": truncated}
    )


# -- spreadsheets ------------------------------------------------------------


def _format_rows(rows: list[list[str]], label: str | None = None) -> tuple[str, int, bool]:
    rows = [row for row in rows if any(cell.strip() for cell in row)]
    total = len(rows)
    shown = rows[: MAX_TABLE_ROWS + 1]  # header plus MAX_TABLE_ROWS data rows
    lines: list[str] = []
    if label:
        lines.append(f"Sheet: {label}")
    for row in shown:
        lines.append(" | ".join(cell.strip() for cell in row))
    truncated = total > len(shown)
    if truncated:
        lines.append(f"[{total - len(shown)} more rows not shown]")
    return "\n".join(lines), max(total - 1, 0), truncated


def parse_csv(path: Path) -> ParsedText:
    raw = _read_text_file(path)
    try:
        dialect = csv.Sniffer().sniff(raw[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = [list(row) for row in csv.reader(io.StringIO(raw), dialect)]
    text, data_rows, truncated = _format_rows(rows)
    return ParsedText(
        text=text,
        meta={
            "char_count": len(text),
            "sheet_count": 1,
            "row_count": data_rows,
            "truncated": truncated,
        },
    )


def _cell_to_str(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def parse_xlsx(path: Path) -> ParsedText:
    from openpyxl import load_workbook  # noqa: PLC0415

    workbook = load_workbook(str(path), read_only=True, data_only=True)
    blocks: list[str] = []
    total_rows = 0
    truncated_any = False
    try:
        for sheet in workbook.worksheets:
            rows = [[_cell_to_str(v) for v in row] for row in sheet.iter_rows(values_only=True)]
            text, data_rows, truncated = _format_rows(rows, label=sheet.title)
            if data_rows or text.count("\n"):
                blocks.append(text)
            total_rows += data_rows
            truncated_any = truncated_any or truncated
        sheet_count = len(workbook.worksheets)
    finally:
        workbook.close()
    text = "\n\n".join(blocks)
    return ParsedText(
        text=text,
        meta={
            "char_count": len(text),
            "sheet_count": sheet_count,
            "row_count": total_rows,
            "truncated": truncated_any,
        },
    )


# -- word --------------------------------------------------------------------


def parse_docx(path: Path) -> ParsedText:
    from docx import Document  # noqa: PLC0415

    document = Document(str(path))
    paragraphs = [p.text for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                paragraphs.append(" | ".join(cells))
    text, truncated = _cap("\n".join(paragraphs))
    return ParsedText(
        text=text,
        meta={"ocr_used": False, "page_count": None, "char_count": len(text), "truncated": truncated},
    )


# -- pdf (embedded text only; scanned PDFs go to a model in document.py) -----


def parse_pdf_text(path: Path) -> ParsedText:
    from pypdf import PdfReader  # noqa: PLC0415

    reader = PdfReader(str(path))
    parts = [(page.extract_text() or "").strip() for page in reader.pages]
    text, truncated = _cap("\n\n".join(p for p in parts if p))
    return ParsedText(
        text=text,
        meta={
            "ocr_used": False,
            "page_count": len(reader.pages),
            "char_count": len(text),
            "truncated": truncated,
        },
    )


# -- email -------------------------------------------------------------------


def _names_only(header_value: str | None) -> str:
    """Keep display names and drop addresses, so the transcript carries who
    was involved without copying everyone's email address into it."""
    if not header_value:
        return ""
    people = []
    for name, address in getaddresses([header_value]):
        if name:
            people.append(name)
        elif address:
            people.append(address.split("@")[0])
    return ", ".join(people)


def _body_text(message: EmailMessage) -> str:
    body = message.get_body(preferencelist=("plain", "html"))
    if body is None:
        return ""
    content = body.get_content()
    if body.get_content_subtype() == "html":
        content, _ = html_to_text(content)
    return content.strip()


def _attachment_names(message: EmailMessage) -> list[str]:
    names = []
    for part in message.iter_attachments():
        filename = part.get_filename()
        if filename:
            names.append(filename)
    return names


def _render_email(message: EmailMessage) -> str:
    lines = [
        f"Subject: {message.get('subject', '').strip()}",
        f"From: {_names_only(message.get('from'))}",
    ]
    to = _names_only(message.get("to"))
    if to:
        lines.append(f"To: {to}")
    if message.get("date"):
        lines.append(f"Date: {message.get('date')}")
    attachments = _attachment_names(message)
    if attachments:
        lines.append(f"Attachments: {', '.join(attachments)}")
    lines.append("")
    lines.append(_body_text(message))
    return "\n".join(lines).strip()


def parse_eml(path: Path) -> ParsedText:
    message = email.message_from_bytes(path.read_bytes(), policy=policy.default)
    assert isinstance(message, EmailMessage)
    text, truncated = _cap(_render_email(message))
    sender = parseaddr(message.get("from", ""))[0] or None
    return ParsedText(
        text=text,
        meta={"char_count": len(text), "message_count": 1, "sender": sender, "truncated": truncated},
    )


def parse_mbox(path: Path) -> ParsedText:
    box = mailbox.mbox(str(path), factory=None, create=False)
    rendered: list[str] = []
    total = 0
    try:
        for raw in box:
            total += 1
            if len(rendered) >= MAX_EMAILS:
                continue
            message = email.message_from_bytes(raw.as_bytes(), policy=policy.default)
            assert isinstance(message, EmailMessage)
            rendered.append(_render_email(message))
    finally:
        box.close()
    joined = "\n\n---\n\n".join(rendered)
    if total > len(rendered):
        joined += f"\n\n[{total - len(rendered)} more messages not read]"
    text, truncated = _cap(joined)
    return ParsedText(
        text=text,
        meta={
            "char_count": len(text),
            "message_count": total,
            "truncated": truncated or total > len(rendered),
        },
    )


PARSERS = {
    "text": parse_text,
    "markdown": parse_text,
    "html": parse_html,
    "csv": parse_csv,
    "xlsx": parse_xlsx,
    "docx": parse_docx,
    "eml": parse_eml,
    "mbox": parse_mbox,
}
