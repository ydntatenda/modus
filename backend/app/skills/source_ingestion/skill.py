"""Source ingestion skill.

One public async function, `ingest_source`, dispatches on modality to an
internal registry. Each modality maps a raw artefact (typed text, an
audio or video file, a document, a spreadsheet, a photo, an email
export, a structured chat or a web link) into one assembled string plus
a small metadata dictionary. The workflow's assembled transcript is the
ordered concatenation of every ready source's assembled_text.

The registry is the single place a future connector slots in. Voice and
screen reuse the existing transcription and screen-analysis skills;
files are read in `document.py` and `parsers.py`; links in `web.py`.
"""
from __future__ import annotations

from typing import Any, Awaitable, Callable

from pydantic import BaseModel, Field

from app.skills.screen_analysis import analyze_screen_recording
from app.skills.voice_transcription import transcribe_audio

from .chat import assemble_chat_transcript
from .document import ingest_file
from .formats import FORMATS_FOR_MODALITY, detect_format
from .web import fetch_url_text


class IngestResult(BaseModel):
    assembled_text: str
    meta: dict = Field(default_factory=dict)


IngestFn = Callable[..., Awaitable[IngestResult]]


async def _ingest_text(*, raw_text: str | None, **_: Any) -> IngestResult:
    if raw_text is None:
        raise ValueError("text modality requires raw_text")
    return IngestResult(assembled_text=raw_text, meta={"char_count": len(raw_text)})


async def _ingest_voice(*, raw_path: str | None, **_: Any) -> IngestResult:
    if not raw_path:
        raise ValueError("voice modality requires raw_path")
    transcript = await transcribe_audio(raw_path)
    return IngestResult(assembled_text=transcript, meta={"char_count": len(transcript)})


async def _ingest_screen(*, raw_path: str | None, **_: Any) -> IngestResult:
    if not raw_path:
        raise ValueError("screen modality requires raw_path")
    transcript = await analyze_screen_recording(raw_path)
    return IngestResult(assembled_text=transcript, meta={"char_count": len(transcript)})


def _file_handler(modality: str) -> IngestFn:
    async def handler(
        *,
        raw_path: str | None,
        clients: dict | None = None,
        allow_models: bool = True,
        **_: Any,
    ) -> IngestResult:
        if not raw_path:
            raise ValueError(f"{modality} modality requires raw_path")
        fmt = detect_format(raw_path)
        if fmt not in FORMATS_FOR_MODALITY[modality]:
            raise ValueError(f"a {fmt} file is not a {modality} source")
        clients = clients or {}
        return await ingest_file(
            raw_path,
            fmt=fmt,
            vision_client=clients.get("vision"),
            gemini_client=clients.get("gemini"),
            allow_models=allow_models,
        )

    return handler


async def _ingest_chat(*, chat_messages: list[dict] | None, **_: Any) -> IngestResult:
    if chat_messages is None:
        raise ValueError("chat modality requires chat_messages")
    return assemble_chat_transcript(chat_messages)


async def _ingest_url(*, url: str | None, clients: dict | None = None, **_: Any) -> IngestResult:
    if not url:
        raise ValueError("url modality requires url")
    clients = clients or {}
    kwargs: dict[str, Any] = {}
    if "fetcher" in clients:
        kwargs["fetcher"] = clients["fetcher"]
    if "resolver" in clients:
        kwargs["resolver"] = clients["resolver"]
    text, meta = await fetch_url_text(url, **kwargs)
    return IngestResult(assembled_text=text, meta=meta)


async def _ingest_connector(**_: Any) -> IngestResult:
    raise NotImplementedError(
        "connector ingestion is the future seam for Slack, Drive and line-of-business systems. "
        "No implementation yet, by design."
    )


_REGISTRY: dict[str, IngestFn] = {
    "text": _ingest_text,
    "voice": _ingest_voice,
    "screen": _ingest_screen,
    "document": _file_handler("document"),
    "spreadsheet": _file_handler("spreadsheet"),
    "image": _file_handler("image"),
    "email": _file_handler("email"),
    "chat": _ingest_chat,
    "url": _ingest_url,
    "connector": _ingest_connector,
}


SUPPORTED_MODALITIES = tuple(_REGISTRY.keys())


async def ingest_source(
    modality: str,
    *,
    raw_path: str | None = None,
    raw_text: str | None = None,
    chat_messages: list[dict] | None = None,
    url: str | None = None,
    clients: dict | None = None,
    allow_models: bool = True,
) -> IngestResult:
    """Turn one raw source into assembled text.

    `clients` is for tests and offline runs: it can carry `vision`
    (an OpenAI-shaped client), `gemini`, and for links `fetcher` and
    `resolver`. Production callers leave it out.

    `allow_models=False` refuses any file that would need a model to read
    (photos and scanned PDFs). People import uses it so a CV is never sent
    to a model before its contact details are redacted.
    """
    handler = _REGISTRY.get(modality)
    if handler is None:
        raise ValueError(
            f"unknown source modality {modality!r}; expected one of {SUPPORTED_MODALITIES}"
        )
    return await handler(
        raw_path=raw_path,
        raw_text=raw_text,
        chat_messages=chat_messages,
        url=url,
        clients=clients,
        allow_models=allow_models,
    )
