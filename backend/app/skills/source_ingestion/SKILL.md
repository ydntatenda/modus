# source_ingestion

Turns any raw source a small team already has into the plain text extraction reads. One typed function sits behind a registry, so every modality shares an interface and a future connector is one new row, not new branching in `api/capture.py`.

## public surface

```python
async def ingest_source(
    modality: str,
    *,
    raw_path: str | None = None,
    raw_text: str | None = None,
    chat_messages: list[dict] | None = None,
    url: str | None = None,
    clients: dict | None = None,   # stub clients for tests and offline runs
) -> IngestResult                  # assembled_text: str, meta: dict
```

The package also exports three pure helpers from `formats.py`: `resolve_modality`, `size_limit` and `UnsupportedFormatError`. They exist so the API can refuse a file with a 415 or a 413 before anything touches disk. None of them call a model, so the one-async-function rule still holds.

## modalities and formats

| modality | formats | reader | model |
|---|---|---|---|
| text | typed or pasted text | passthrough | none |
| voice | browser recording, uploaded mp3, m4a, wav, ogg, flac, webm | `voice_transcription` | OpenAI Whisper |
| screen | browser recording, uploaded mp4, mov, webm, mkv | `screen_analysis` | Gemini |
| document | pdf, docx, txt, md, html | `parsers.py`, scanned PDFs in `document.py` | none, or Gemini for a scanned PDF |
| spreadsheet | csv, tsv, xlsx | `parsers.py` | none |
| image | png, jpeg, webp, gif (photos of forms, whiteboards, receipts) | `document.read_image` | OpenAI vision |
| email | eml, mbox | `parsers.py` | none |
| chat | structured Q and A turns | `chat.py` | none |
| url | one public web page | `web.py` | none |
| connector | none yet | raises `NotImplementedError` | none |

A multipart upload can send `modality=auto` and the server picks the modality from the extension, falling back to the content type. Older clients that send every file as `document` still work: images, spreadsheets and email are rerouted to their own reader.

## why the parsers look the way they do

- **Tables keep their headers.** CSV and every sheet of an xlsx become pipe-separated rows under the header row, so "par 6, on hand 2" stays attached to "flour". Each table stops at 200 rows with a note giving the count left out.
- **Email keeps names, drops addresses.** The transcript says who wrote to whom without copying every address into the text a model reads. Attachments are listed by name only. An mbox stops after 200 messages, with a note.
- **Everything is capped at 200,000 characters** with a visible truncation note, never a silent cut.
- **Text files are decoded as UTF-8, then Windows-1252, then Latin-1,** so a till export saved on an old PC still reads.

## model split

OpenAI handles text, audio and vision: Whisper for audio, the vision model (`OPENAI_VISION_MODEL`) for photos. Gemini handles video and scanned PDFs, because it reads a PDF upload directly and so the container needs no rasteriser. Born-digital PDFs, Word files, spreadsheets, email and web pages never reach a model at this stage.

## links

`web.py` fetches one page with a 10 second timeout, a 2 MB cap and at most three redirects. Before every hop it resolves the host and refuses loopback, private, link-local, reserved and multicast addresses, so a pasted link cannot read the server's own network. It does not render JavaScript; a page that comes back nearly empty is refused with advice to paste the text instead. Known gap: the address is checked before the request, so a host that changes its DNS answer between the check and the connection is not caught.

## limits

Per-modality upload caps in `formats.SIZE_LIMITS`: 25 MB voice (Whisper's own limit), 200 MB screen, 20 MB documents and images, 10 MB spreadsheets and email.

## failure model

Each reader raises on bad input or an upstream failure, with a message a person can act on ("Save it as .docx and upload again"). File sources run in a background task (`core/background.py`) with bounded retry, and a terminal failure is written to the source row so the operator can retry without re-uploading. Re-running ingestion overwrites `assembled_text`, so retries are idempotent. Link sources are fetched inline, so a bad link is a 422 straight away.

## tests

`tests/test_ingestion_formats.py` generates small files of every format at run time (see `tests/sample_files.py`) and stubs the vision, Gemini, Whisper and fetch clients. `tests/test_capture_upload_api.py` pins the HTTP contract.
