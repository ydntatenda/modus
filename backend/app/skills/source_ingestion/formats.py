"""File format detection and upload limits.

Capture accepts almost any file a small business already has lying
around. This module decides, from a file name and an optional content
type, which parser reads it and which source modality it becomes. It is
pure so the API can reject a file before anything is written to disk.
"""
from __future__ import annotations

from pathlib import Path
from typing import Literal

FileFormat = Literal[
    "pdf",
    "docx",
    "text",
    "markdown",
    "html",
    "csv",
    "xlsx",
    "image",
    "eml",
    "mbox",
    "audio",
    "video",
]


class UnsupportedFormatError(ValueError):
    """Raised when a file is a type Modus cannot read."""


_EXTENSIONS: dict[str, FileFormat] = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".txt": "text",
    ".text": "text",
    ".log": "text",
    ".md": "markdown",
    ".markdown": "markdown",
    ".html": "html",
    ".htm": "html",
    ".csv": "csv",
    ".tsv": "csv",
    ".xlsx": "xlsx",
    ".xlsm": "xlsx",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".webp": "image",
    ".gif": "image",
    ".eml": "eml",
    ".mbox": "mbox",
    ".mp3": "audio",
    ".m4a": "audio",
    ".wav": "audio",
    ".ogg": "audio",
    ".oga": "audio",
    ".flac": "audio",
    ".mpga": "audio",
    ".mp4": "video",
    ".mov": "video",
    ".webm": "video",
    ".mkv": "video",
}

# Content types we trust when the file name has no useful extension.
_CONTENT_TYPES: dict[str, FileFormat] = {
    "application/pdf": "pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "text/plain": "text",
    "text/markdown": "markdown",
    "text/html": "html",
    "text/csv": "csv",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
    "message/rfc822": "eml",
    "application/mbox": "mbox",
}

# Formats that are recognisably office files but that Modus does not read.
# Named so the error can say what to do instead.
_KNOWN_UNSUPPORTED: dict[str, str] = {
    ".doc": "Save it as .docx and upload again.",
    ".xls": "Save it as .xlsx or .csv and upload again.",
    ".ppt": "Export it as PDF and upload again.",
    ".pptx": "Export it as PDF and upload again.",
    ".pages": "Export it as PDF or .docx and upload again.",
    ".numbers": "Export it as .xlsx or .csv and upload again.",
    ".heic": "Save the photo as JPEG or PNG and upload again.",
    ".zip": "Unzip it and upload the files one at a time.",
}

# Which source modality each format becomes. Audio rides the voice
# modality and video rides the screen modality, so an uploaded phone
# recording goes through the same skills as one recorded in the browser.
MODALITY_FOR_FORMAT: dict[FileFormat, str] = {
    "pdf": "document",
    "docx": "document",
    "text": "document",
    "markdown": "document",
    "html": "document",
    "csv": "spreadsheet",
    "xlsx": "spreadsheet",
    "image": "image",
    "eml": "email",
    "mbox": "email",
    "audio": "voice",
    "video": "screen",
}

_MB = 1024 * 1024

# Upload caps per modality, in bytes. Whisper refuses audio over 25 MB.
SIZE_LIMITS: dict[str, int] = {
    "voice": 25 * _MB,
    "screen": 200 * _MB,
    "document": 20 * _MB,
    "image": 20 * _MB,
    "spreadsheet": 10 * _MB,
    "email": 10 * _MB,
}

# Formats each file modality accepts. A file sent under an explicit
# modality must be one of these.
FORMATS_FOR_MODALITY: dict[str, set[FileFormat]] = {}
for _fmt, _modality in MODALITY_FOR_FORMAT.items():
    FORMATS_FOR_MODALITY.setdefault(_modality, set()).add(_fmt)


def detect_format(filename: str | None, content_type: str | None = None) -> FileFormat:
    """Return the format of a file from its name, falling back to its content type."""
    suffix = Path(filename or "").suffix.lower()
    if suffix in _EXTENSIONS:
        return _EXTENSIONS[suffix]
    if suffix in _KNOWN_UNSUPPORTED:
        raise UnsupportedFormatError(
            f"{suffix} files are not supported. {_KNOWN_UNSUPPORTED[suffix]}"
        )
    base_type = (content_type or "").split(";")[0].strip().lower()
    if base_type in _CONTENT_TYPES:
        return _CONTENT_TYPES[base_type]
    if base_type.startswith("image/"):
        return "image"
    if base_type.startswith("audio/"):
        return "audio"
    if base_type.startswith("video/"):
        return "video"
    label = suffix or base_type or "this file"
    raise UnsupportedFormatError(
        f"Modus cannot read {label}. Supported: PDF, Word (.docx), text, Markdown, HTML, "
        "CSV, Excel (.xlsx), images (PNG, JPEG, WebP, GIF), email (.eml, .mbox), "
        "audio (MP3, M4A, WAV, OGG, FLAC) and video (MP4, MOV, WebM)."
    )


def resolve_modality(
    requested: str, filename: str | None, content_type: str | None = None
) -> tuple[str, FileFormat]:
    """Return the modality and format for an upload.

    `requested` is either "auto" (pick from the file) or an explicit file
    modality, which must agree with the detected format. Browser voice
    and screen recordings arrive as .webm, which detects as video, so the
    explicit voice modality accepts any audio or video container.
    """
    fmt = detect_format(filename, content_type)
    if requested == "auto":
        return MODALITY_FOR_FORMAT[fmt], fmt
    # "document" is what older clients send for any file. Route spreadsheets,
    # images and email to their own reader rather than refusing them.
    if requested == "document" and MODALITY_FOR_FORMAT[fmt] in {"image", "spreadsheet", "email"}:
        return MODALITY_FOR_FORMAT[fmt], fmt
    if requested == "voice" and fmt in {"audio", "video"}:
        return "voice", fmt
    allowed = FORMATS_FOR_MODALITY.get(requested)
    if allowed is None:
        raise UnsupportedFormatError(f"{requested} is not a file modality")
    if fmt not in allowed:
        raise UnsupportedFormatError(
            f"a {fmt} file cannot be added as a {requested} source; "
            f"try adding it as {MODALITY_FOR_FORMAT[fmt]}"
        )
    return requested, fmt


def size_limit(modality: str) -> int:
    return SIZE_LIMITS.get(modality, 20 * _MB)
