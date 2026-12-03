"""File source ingestion: documents, spreadsheets, images and email.

Most files are read deterministically by `parsers.py`. Two cases need a
model:

- **images** (photos of paper forms, whiteboards, receipts, screenshots)
  go to OpenAI vision, which transcribes what it can see;
- **scanned PDFs** (pypdf finds no embedded text on any page) go to
  Gemini, which reads a PDF upload directly and so needs no rasterising
  dependency in the container.

Both model calls accept an injected client so tests run offline.
"""
from __future__ import annotations

import asyncio
import base64
import mimetypes
from pathlib import Path
from typing import TYPE_CHECKING, Any

from app.config import get_settings

from .formats import FileFormat, detect_format
from .parsers import PARSERS, parse_pdf_text

if TYPE_CHECKING:
    from .skill import IngestResult


IMAGE_EXTRACTION_PROMPT = (
    "You are reading one image from a small business: a photo of a paper "
    "form, a whiteboard, a receipt, a handwritten checklist, or a screenshot. "
    "Write a clean plain-text transcription of everything you can read: "
    "headings, field labels and their values, table rows, list items, "
    "arrows or boxes that show an order of steps, and handwritten notes. "
    "Keep the visual order. Mark anything you cannot read as [unreadable]. "
    "Do not invent content and do not add commentary. If the image shows a "
    "process (boxes and arrows on a whiteboard, numbered steps), finish with "
    "a line 'Order shown:' followed by the steps in the order the image gives."
)

SCANNED_PDF_PROMPT = (
    "You are reading a scanned PDF page-by-page. For each page produce a "
    "clean plain-text rendering of every visible field label, value, "
    "heading, and table row, preserving order within the page. Begin "
    "each page with a line of the form '--- Page N ---'. Do not invent "
    "content you cannot see and do not add commentary."
)


async def ingest_file(
    raw_path: str,
    *,
    fmt: FileFormat | None = None,
    vision_client: Any | None = None,
    gemini_client: Any | None = None,
    allow_models: bool = True,
) -> "IngestResult":
    from .skill import IngestResult  # local import avoids circular dep at module load

    path = Path(raw_path)
    fmt = fmt or detect_format(path.name)

    if fmt == "pdf":
        return await _ingest_pdf(path, gemini_client=gemini_client, allow_models=allow_models)
    if fmt == "image":
        if not allow_models:
            raise ValueError(_NEEDS_MODEL)
        text = await read_image(path, client=vision_client)
        return IngestResult(
            assembled_text=text,
            meta={"format": "image", "ocr_used": True, "page_count": 1, "char_count": len(text)},
        )
    parser = PARSERS.get(fmt)
    if parser is None:
        raise ValueError(f"{fmt} files are not read as documents")
    parsed = await asyncio.to_thread(parser, path)
    if not parsed.text.strip():
        raise ValueError(f"no readable text found in {path.name}")
    return IngestResult(assembled_text=parsed.text, meta={"format": fmt, **parsed.meta})


# Kept for callers that predate the wider format list.
async def ingest_document(raw_path: str) -> "IngestResult":
    return await ingest_file(raw_path)


_NEEDS_MODEL = (
    "this file is a scan or a photo, so reading it would send it to a model before "
    "contact details can be removed. Upload a text PDF, a Word file or plain text instead"
)


async def _ingest_pdf(
    path: Path, *, gemini_client: Any | None, allow_models: bool = True
) -> "IngestResult":
    from .skill import IngestResult

    parsed = await asyncio.to_thread(parse_pdf_text, path)
    if parsed.text.strip():
        return IngestResult(assembled_text=parsed.text, meta={"format": "pdf", **parsed.meta})
    if not allow_models:
        raise ValueError(_NEEDS_MODEL)

    text = await _gemini_read_scanned_pdf(path, client=gemini_client)
    return IngestResult(
        assembled_text=text,
        meta={
            "format": "pdf",
            "ocr_used": True,
            "page_count": parsed.meta.get("page_count"),
            "char_count": len(text),
        },
    )


def image_data_url(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


async def read_image(path: Path, *, client: Any | None = None) -> str:
    """Transcribe an image with OpenAI vision."""
    if client is None:
        from app.services.openai_client import get_openai_client  # noqa: PLC0415

        client = get_openai_client()
    settings = get_settings()
    response = await client.responses.create(
        model=settings.openai_vision_model,
        input=[
            {
                "role": "user",
                "content": [
                    {"type": "input_text", "text": IMAGE_EXTRACTION_PROMPT},
                    {"type": "input_image", "image_url": image_data_url(path)},
                ],
            }
        ],
    )
    return (response.output_text or "").strip()


async def _gemini_read_scanned_pdf(path: Path, *, client: Any | None = None) -> str:
    """Send the whole PDF to Gemini for an OCR-style read."""
    if client is None:
        from app.services.gemini_client import get_gemini_client  # noqa: PLC0415

        client = get_gemini_client()
    settings = get_settings()
    uploaded = await asyncio.to_thread(client.files.upload, file=str(path))
    response = await asyncio.to_thread(
        client.models.generate_content,
        model=settings.gemini_video_model,
        contents=[uploaded, SCANNED_PDF_PROMPT],
    )
    return response.text or ""
