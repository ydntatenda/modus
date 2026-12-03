"""Remove contact details from text before a model reads it.

Used on CVs and self-descriptions when the person adding them leaves
"remove contact details" ticked, which is the default. It is a pattern
pass, not a guarantee: it catches email addresses, phone numbers, street
addresses with a number and a street word, US ZIP and UK postcodes, and
profile links. Names are kept, because the profile needs one.
"""
from __future__ import annotations

import re

from pydantic import BaseModel

_EMAIL = re.compile(r"[\w.+'-]+@[\w-]+(?:\.[\w-]+)+")
_URL = re.compile(
    r"\b(?:https?://)?(?:www\.)?(?:linkedin\.com|github\.com|x\.com|twitter\.com|"
    r"facebook\.com|instagram\.com)/[^\s,;)]+",
    re.IGNORECASE,
)
_PHONE = re.compile(
    r"(?<![\w/])(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)[\s.-]?)?\d{2,4}(?:[\s.-]\d{2,4}){1,3}(?![\w/])"
)
_STREET_WORDS = (
    r"street|st|road|rd|avenue|ave|lane|ln|drive|dr|boulevard|blvd|court|ct|way|place|pl|"
    r"terrace|close|crescent|parkway|pkwy|highway|hwy|square|sq"
)
_STREET = re.compile(
    rf"\b\d{{1,5}}[a-z]?\s+(?:[A-Z][\w'-]*\s+){{1,4}}(?:{_STREET_WORDS})\b\.?"
    r"(?:,?\s*(?:apt|apartment|suite|unit|flat)\s*[\w-]+)?",
    re.IGNORECASE,
)
_ZIP = re.compile(r"\b\d{5}(?:-\d{4})?\b")
_UK_POSTCODE = re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b")
_LABELLED = re.compile(
    r"^\s*(?:e-?mail|phone|tel|mobile|cell|address|home address)\s*:.*$",
    re.IGNORECASE | re.MULTILINE,
)


class RedactionResult(BaseModel):
    text: str
    counts: dict[str, int]

    @property
    def total(self) -> int:
        return sum(self.counts.values())


def _sub(pattern: re.Pattern[str], token: str, text: str) -> tuple[str, int]:
    return pattern.subn(token, text)


def _phone_sub(text: str) -> tuple[str, int]:
    count = 0

    def replace(match: re.Match[str]) -> str:
        nonlocal count
        digits = re.sub(r"\D", "", match.group(0))
        # Years ("2019 2023"), short counts and date-like runs are left alone.
        if len(digits) < 7 or len(digits) > 15:
            return match.group(0)
        count += 1
        return "[phone removed]"

    return _PHONE.sub(replace, text), count


def redact_contact_details(text: str) -> RedactionResult:
    counts: dict[str, int] = {}
    text, counts["labelled_lines"] = _sub(_LABELLED, "[contact line removed]", text)
    text, counts["emails"] = _sub(_EMAIL, "[email removed]", text)
    text, counts["profile_links"] = _sub(_URL, "[link removed]", text)
    text, counts["street_addresses"] = _sub(_STREET, "[address removed]", text)
    text, counts["phones"] = _phone_sub(text)
    text, uk = _sub(_UK_POSTCODE, "[postcode removed]", text)
    text, us = _sub(_ZIP, "[postcode removed]", text)
    counts["postcodes"] = uk + us
    return RedactionResult(text=text, counts=counts)
