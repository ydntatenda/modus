"""URL sources: fetch a page and keep its readable text.

A team's process is often already half written down on a web page: a
supplier's ordering instructions, a help article for the till system, a
shared doc published to the web. This fetches one page, refuses
addresses inside private networks, caps the size, and reduces the HTML
to text with the same extractor the HTML file parser uses. There is no
JavaScript rendering, so a page that only draws itself in the browser
comes back nearly empty and the caller is told so.
"""
from __future__ import annotations

import asyncio
import ipaddress
import socket
from collections.abc import Awaitable, Callable
from urllib.parse import urlparse

from pydantic import BaseModel

from .parsers import html_to_text

MAX_PAGE_BYTES = 2 * 1024 * 1024
FETCH_TIMEOUT_SECONDS = 10.0
MAX_REDIRECTS = 3


class FetchedPage(BaseModel):
    url: str
    status_code: int
    content_type: str
    body: bytes


Fetcher = Callable[[str], Awaitable[FetchedPage]]
Resolver = Callable[[str], list[str]]


class UrlRejectedError(ValueError):
    """The URL is malformed, not http(s), or points somewhere private."""


def _default_resolver(host: str) -> list[str]:
    infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    return [info[4][0] for info in infos]


def check_url(url: str, *, resolver: Resolver = _default_resolver) -> str:
    """Validate a URL for fetching and return it normalised.

    Rejects non-http schemes, credentials in the URL, and any host that
    resolves to a loopback, private, link-local, reserved or multicast
    address, so a pasted link cannot be used to read the server's own
    network.
    """
    candidate = url.strip()
    if "://" not in candidate:
        candidate = "https://" + candidate
    parsed = urlparse(candidate)
    if parsed.scheme not in {"http", "https"}:
        raise UrlRejectedError("only http and https links can be added")
    if not parsed.hostname:
        raise UrlRejectedError("that link has no host name")
    if parsed.username or parsed.password:
        raise UrlRejectedError("links with a user name or password in them are not fetched")
    try:
        addresses = resolver(parsed.hostname)
    except OSError as exc:
        raise UrlRejectedError(f"could not find {parsed.hostname}") from exc
    if not addresses:
        raise UrlRejectedError(f"could not find {parsed.hostname}")
    for address in addresses:
        ip = ipaddress.ip_address(address.split("%")[0])
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            raise UrlRejectedError("links to private or local network addresses are not fetched")
    return candidate


async def _httpx_fetch(url: str) -> FetchedPage:
    import httpx  # noqa: PLC0415

    current = url
    async with httpx.AsyncClient(timeout=FETCH_TIMEOUT_SECONDS, follow_redirects=False) as client:
        for _ in range(MAX_REDIRECTS + 1):
            await asyncio.to_thread(check_url, current)
            async with client.stream(
                "GET", current, headers={"User-Agent": "Modus/0.3 (+workflow capture)"}
            ) as response:
                if response.is_redirect and response.headers.get("location"):
                    current = str(response.url.join(response.headers["location"]))
                    continue
                chunks: list[bytes] = []
                size = 0
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
                    if size > MAX_PAGE_BYTES:
                        raise ValueError("that page is larger than 2 MB, so it was not read")
                    chunks.append(chunk)
                return FetchedPage(
                    url=str(response.url),
                    status_code=response.status_code,
                    content_type=response.headers.get("content-type", ""),
                    body=b"".join(chunks),
                )
    raise ValueError("that link redirected too many times")


async def fetch_url_text(
    url: str,
    *,
    fetcher: Fetcher | None = None,
    resolver: Resolver = _default_resolver,
) -> tuple[str, dict]:
    """Fetch a page and return (text, meta)."""
    checked = check_url(url, resolver=resolver)
    page = await (fetcher or _httpx_fetch)(checked)
    if page.status_code >= 400:
        raise ValueError(f"the page answered with HTTP {page.status_code}")
    content_type = page.content_type.split(";")[0].strip().lower()
    decoded = page.body.decode("utf-8", errors="replace")
    if content_type in {"text/plain", "text/markdown"}:
        text, title = decoded.strip(), None
    elif content_type in {"text/html", "application/xhtml+xml", ""}:
        text, title = html_to_text(decoded)
    else:
        raise ValueError(
            f"that link is a {content_type} file, not a web page; download it and upload the file"
        )
    if len(text.strip()) < 40:
        raise ValueError(
            "that page has almost no readable text. It may need JavaScript to show its "
            "content; copy the text and paste it as a typed source instead"
        )
    header = f"Web page: {title}\nURL: {page.url}\n\n" if title else f"URL: {page.url}\n\n"
    body = header + text
    return body, {"url": page.url, "title": title, "char_count": len(body)}
