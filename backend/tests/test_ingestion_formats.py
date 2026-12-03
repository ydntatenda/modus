"""Per-format parsers, detection and limits for any-modality capture.

Every file here is generated in tmp_path. Model-backed paths (vision,
scanned PDFs, audio, video) run against stub clients.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.skills.source_ingestion import (
    UnsupportedFormatError,
    ingest_source,
    resolve_modality,
    size_limit,
)
from app.skills.source_ingestion import skill as ingestion_skill
from app.skills.source_ingestion.formats import detect_format
from app.skills.source_ingestion.parsers import MAX_TABLE_ROWS, html_to_text
from app.skills.source_ingestion.web import FetchedPage, UrlRejectedError, check_url

from .sample_files import (
    make_email,
    write_blank_pdf,
    write_docx,
    write_eml,
    write_mbox,
    write_pdf,
    write_png,
    write_xlsx,
)

# -- detection ----------------------------------------------------------------


@pytest.mark.parametrize(
    "name, content_type, expected",
    [
        ("sop.pdf", None, "pdf"),
        ("Notes.DOCX", None, "docx"),
        ("notes.txt", None, "text"),
        ("readme.md", None, "markdown"),
        ("page.html", None, "html"),
        ("stock.csv", None, "csv"),
        ("stock.xlsx", None, "xlsx"),
        ("whiteboard.jpg", None, "image"),
        ("thread.eml", None, "eml"),
        ("inbox.mbox", None, "mbox"),
        ("memo.m4a", None, "audio"),
        ("walkthrough.mov", None, "video"),
        ("blob", "image/png", "image"),
        ("blob", "audio/mpeg", "audio"),
        ("blob", "text/csv; charset=utf-8", "csv"),
    ],
)
def test_detect_format(name, content_type, expected) -> None:
    assert detect_format(name, content_type) == expected


@pytest.mark.parametrize("name", ["old.doc", "deck.pptx", "photo.heic", "bundle.zip", "x.exe"])
def test_unsupported_formats_raise_with_advice(name) -> None:
    with pytest.raises(UnsupportedFormatError) as info:
        detect_format(name)
    assert "upload" in str(info.value) or "Supported" in str(info.value)


def test_auto_modality_routes_each_family() -> None:
    assert resolve_modality("auto", "a.csv") == ("spreadsheet", "csv")
    assert resolve_modality("auto", "a.png") == ("image", "image")
    assert resolve_modality("auto", "a.mbox") == ("email", "mbox")
    assert resolve_modality("auto", "a.mp3") == ("voice", "audio")
    assert resolve_modality("auto", "a.mp4") == ("screen", "video")
    assert resolve_modality("auto", "a.md") == ("document", "markdown")


def test_browser_voice_recording_webm_is_accepted_as_voice() -> None:
    assert resolve_modality("voice", "recording.webm") == ("voice", "video")


def test_document_modality_reroutes_images_and_sheets() -> None:
    assert resolve_modality("document", "receipt.jpg") == ("image", "image")
    assert resolve_modality("document", "orders.xlsx") == ("spreadsheet", "xlsx")


def test_explicit_modality_must_match_the_file() -> None:
    with pytest.raises(UnsupportedFormatError):
        resolve_modality("spreadsheet", "notes.pdf")


def test_size_limits_are_per_modality() -> None:
    assert size_limit("voice") == 25 * 1024 * 1024
    assert size_limit("screen") > size_limit("document") > size_limit("spreadsheet")


# -- deterministic parsers ----------------------------------------------------


async def test_plain_text_and_markdown(tmp_path) -> None:
    path = tmp_path / "steps.md"
    path.write_text("# Closing up\r\n\r\n1. Count the till\r\n2. Lock the back door\r\n")
    result = await ingest_source("document", raw_path=str(path))
    assert result.assembled_text == "# Closing up\n\n1. Count the till\n2. Lock the back door"
    assert result.meta["format"] == "markdown"


async def test_text_in_windows_encoding_is_decoded(tmp_path) -> None:
    path = tmp_path / "old.txt"
    path.write_bytes("Café order: £12".encode("cp1252"))
    result = await ingest_source("document", raw_path=str(path))
    assert result.assembled_text == "Café order: £12"


async def test_html_drops_scripts_and_keeps_structure(tmp_path) -> None:
    path = tmp_path / "page.html"
    path.write_text(
        "<html><head><title>Ordering guide</title><style>p{}</style></head>"
        "<body><h1>How to order</h1><script>track()</script>"
        "<ul><li>Email the order by 2pm</li><li>Quote the account number</li></ul>"
        "<table><tr><th>Item</th><th>Unit</th></tr><tr><td>Flour</td><td>16kg</td></tr></table>"
        "</body></html>"
    )
    result = await ingest_source("document", raw_path=str(path))
    text = result.assembled_text
    assert "track()" not in text and "p{}" not in text
    assert "- Email the order by 2pm" in text
    assert "Item | Unit" in text and "Flour | 16kg" in text
    assert result.meta["title"] == "Ordering guide"


async def test_docx_paragraphs_and_tables(tmp_path) -> None:
    path = write_docx(
        tmp_path / "rules.docx",
        ["Orders over £400 need the owner's sign-off.", ""],
        table=[["Supplier", "Cut-off"], ["Mill", "Thursday 2pm"]],
    )
    result = await ingest_source("document", raw_path=str(path))
    assert "Orders over £400" in result.assembled_text
    assert "Mill | Thursday 2pm" in result.assembled_text


async def test_pdf_with_embedded_text_skips_ocr(tmp_path) -> None:
    path = write_pdf(tmp_path / "sheet.pdf", ["Par sheet", "Flour 6 sacks"])
    result = await ingest_source("document", raw_path=str(path))
    assert "Par sheet" in result.assembled_text and "Flour 6 sacks" in result.assembled_text
    assert result.meta["ocr_used"] is False
    assert result.meta["page_count"] == 1


async def test_scanned_pdf_falls_back_to_gemini(tmp_path) -> None:
    path = write_blank_pdf(tmp_path / "scan.pdf")
    calls = []

    class _Files:
        def upload(self, file):
            calls.append(("upload", file))
            return "uploaded"

    class _Models:
        def generate_content(self, model, contents):
            calls.append(("generate", contents[0]))
            return SimpleNamespace(text="--- Page 1 ---\nDelivery note")

    gemini = SimpleNamespace(files=_Files(), models=_Models())
    result = await ingest_source("document", raw_path=str(path), clients={"gemini": gemini})
    assert result.assembled_text.endswith("Delivery note")
    assert result.meta["ocr_used"] is True
    assert calls[0] == ("upload", str(path))


async def test_csv_renders_rows_under_headers(tmp_path) -> None:
    path = tmp_path / "par.csv"
    path.write_text("item,par,on_hand\nflour,6,2\nbutter,10,7\n,,\n")
    result = await ingest_source("spreadsheet", raw_path=str(path))
    assert result.assembled_text.splitlines() == [
        "item | par | on_hand",
        "flour | 6 | 2",
        "butter | 10 | 7",
    ]
    assert result.meta["row_count"] == 2


async def test_semicolon_csv_is_sniffed(tmp_path) -> None:
    path = tmp_path / "eu.csv"
    path.write_text("item;qty\nyeast;3\n")
    result = await ingest_source("spreadsheet", raw_path=str(path))
    assert "yeast | 3" in result.assembled_text


async def test_long_csv_is_cut_with_a_note(tmp_path) -> None:
    path = tmp_path / "long.csv"
    path.write_text("n\n" + "\n".join(str(i) for i in range(MAX_TABLE_ROWS + 50)))
    result = await ingest_source("spreadsheet", raw_path=str(path))
    assert result.assembled_text.endswith("[50 more rows not shown]")
    assert result.meta["truncated"] is True


async def test_xlsx_reads_every_sheet(tmp_path) -> None:
    path = write_xlsx(
        tmp_path / "orders.xlsx",
        {
            "Par levels": [["Item", "Par"], ["Flour", 6], ["Sugar", 2.0]],
            "Suppliers": [["Name", "Day"], ["Mill", "Thursday"]],
        },
    )
    result = await ingest_source("spreadsheet", raw_path=str(path))
    text = result.assembled_text
    assert "Sheet: Par levels" in text and "Flour | 6" in text and "Sugar | 2" in text
    assert "Sheet: Suppliers" in text and "Mill | Thursday" in text
    assert result.meta["sheet_count"] == 2
    assert result.meta["row_count"] == 3


async def test_eml_keeps_names_not_addresses(tmp_path) -> None:
    message = make_email(
        "Short delivery on Tuesday",
        "Sample Mill Orders <orders@mill.example>",
        "Head Baker <baker@bakery.example>",
        "We were two sacks short. A credit note will follow.",
        attachment=("credit-note.pdf", b"%PDF"),
    )
    path = write_eml(tmp_path / "thread.eml", message)
    result = await ingest_source("email", raw_path=str(path))
    text = result.assembled_text
    assert "Subject: Short delivery on Tuesday" in text
    assert "From: Sample Mill Orders" in text
    assert "@" not in text
    assert "Attachments: credit-note.pdf" in text
    assert "two sacks short" in text


async def test_html_only_email_is_reduced_to_text(tmp_path) -> None:
    message = make_email("Rota", "a@x.example", "b@x.example", "plain")
    message.clear_content()
    message.set_content("<p>Swap <b>Friday</b> close</p>", subtype="html")
    path = write_eml(tmp_path / "html.eml", message)
    result = await ingest_source("email", raw_path=str(path))
    assert "Swap Friday close" in result.assembled_text


async def test_mbox_reads_every_message_in_order(tmp_path) -> None:
    messages = [
        make_email(f"Order {i}", "Shop <s@x.example>", "Mill <m@x.example>", f"body {i}")
        for i in range(3)
    ]
    path = write_mbox(tmp_path / "orders.mbox", messages)
    result = await ingest_source("email", raw_path=str(path))
    text = result.assembled_text
    assert text.index("Order 0") < text.index("Order 1") < text.index("Order 2")
    assert result.meta["message_count"] == 3


async def test_empty_file_is_an_error(tmp_path) -> None:
    path = tmp_path / "empty.txt"
    path.write_text("   ")
    with pytest.raises(ValueError):
        await ingest_source("document", raw_path=str(path))


async def test_file_under_the_wrong_modality_is_refused(tmp_path) -> None:
    path = tmp_path / "stock.csv"
    path.write_text("a,b\n1,2\n")
    with pytest.raises(ValueError):
        await ingest_source("email", raw_path=str(path))


# -- model-backed formats with stub clients -----------------------------------


class _StubVision:
    def __init__(self, text: str) -> None:
        self.text = text
        self.requests: list[dict] = []
        self.responses = self

    async def create(self, **kwargs):
        self.requests.append(kwargs)
        return SimpleNamespace(output_text=self.text)


async def test_image_goes_to_openai_vision_as_a_data_url(tmp_path) -> None:
    path = write_png(tmp_path / "whiteboard.png")
    vision = _StubVision("Close-down list\nOrder shown: till, floor, alarm")
    result = await ingest_source("image", raw_path=str(path), clients={"vision": vision})
    assert result.assembled_text.startswith("Close-down list")
    assert result.meta["ocr_used"] is True
    content = vision.requests[0]["input"][0]["content"]
    assert content[0]["type"] == "input_text"
    assert content[1]["image_url"].startswith("data:image/png;base64,")


async def test_uploaded_audio_uses_the_voice_skill(tmp_path, monkeypatch) -> None:
    path = tmp_path / "memo.m4a"
    path.write_bytes(b"\x00\x00")
    seen = []

    async def fake_transcribe(file_path: str) -> str:
        seen.append(file_path)
        return "first I check the fridge temperatures"

    monkeypatch.setattr(ingestion_skill, "transcribe_audio", fake_transcribe)
    result = await ingest_source("voice", raw_path=str(path))
    assert result.assembled_text == "first I check the fridge temperatures"
    assert seen == [str(path)]


async def test_uploaded_video_uses_the_screen_skill(tmp_path, monkeypatch) -> None:
    path = tmp_path / "walkthrough.mp4"
    path.write_bytes(b"\x00")

    async def fake_screen(file_path: str) -> str:
        return "[00:01] User opens the till report"

    monkeypatch.setattr(ingestion_skill, "analyze_screen_recording", fake_screen)
    result = await ingest_source("screen", raw_path=str(path))
    assert "till report" in result.assembled_text


# -- urls -----------------------------------------------------------------------


def _public(_host: str) -> list[str]:
    return ["93.184.216.34"]


@pytest.mark.parametrize(
    "url, addresses",
    [
        ("ftp://example.com/file", ["93.184.216.34"]),
        ("http://user:pw@example.com/", ["93.184.216.34"]),
        ("http://localhost/", ["127.0.0.1"]),
        ("http://router.internal/", ["192.168.1.1"]),
        ("http://metadata/", ["169.254.169.254"]),
        ("http://v6/", ["::1"]),
    ],
)
def test_check_url_rejects_unsafe_targets(url, addresses) -> None:
    with pytest.raises(UrlRejectedError):
        check_url(url, resolver=lambda _h: addresses)


def test_check_url_adds_a_scheme() -> None:
    assert check_url("example.com/guide", resolver=_public) == "https://example.com/guide"


async def test_url_source_fetches_and_strips_html() -> None:
    async def fetcher(url: str) -> FetchedPage:
        body = (
            "<html><head><title>Supplier ordering</title></head><body>"
            "<p>Orders placed before 2pm on Thursday arrive on Tuesday morning.</p>"
            "<p>Short deliveries are credited on the next invoice.</p></body></html>"
        )
        return FetchedPage(url=url, status_code=200, content_type="text/html", body=body.encode())

    result = await ingest_source(
        "url",
        url="https://supplier.example/ordering",
        clients={"fetcher": fetcher, "resolver": _public},
    )
    assert result.assembled_text.startswith("Web page: Supplier ordering")
    assert "before 2pm on Thursday" in result.assembled_text
    assert result.meta["title"] == "Supplier ordering"


@pytest.mark.parametrize(
    "status, content_type, body, message",
    [
        (404, "text/html", b"<p>gone</p>", "HTTP 404"),
        (200, "application/pdf", b"%PDF", "not a web page"),
        (200, "text/html", b"<div id=root></div>", "JavaScript"),
    ],
)
async def test_url_source_failures_explain_themselves(status, content_type, body, message) -> None:
    async def fetcher(url: str) -> FetchedPage:
        return FetchedPage(url=url, status_code=status, content_type=content_type, body=body)

    with pytest.raises(ValueError) as info:
        await ingest_source(
            "url", url="https://x.example", clients={"fetcher": fetcher, "resolver": _public}
        )
    assert message in str(info.value)


def test_html_to_text_returns_title() -> None:
    text, title = html_to_text("<title>T</title><p>a</p><p>b</p>")
    assert title == "T" and text == "a\nb"
