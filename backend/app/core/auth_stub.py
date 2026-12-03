"""Hardcoded auth stub.

Replaces what will become a real auth + membership system. Every API
surface that needs to know who the current user is, or look someone up by
name, goes through this module. When real auth lands, only the body of
these helpers changes; the call sites stay put.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.config import get_settings


@dataclass(frozen=True)
class Member:
    id: str
    name: str
    role: str  # "admin" or "member"
    avatar: str


# Demo members. Neutral placeholders so a reviewer can exercise sharing,
# ownership and notification flows without any real people in the repo.
MEMBERS: list[Member] = [
    Member(id="demo_owner", name="Demo Owner", role="admin", avatar="DO"),
    Member(id="demo_staff", name="Demo Staff", role="member", avatar="DS"),
    Member(id="demo_contributor", name="Demo Contributor", role="member", avatar="DC"),
    Member(id="demo_supervisor", name="Demo Supervisor", role="member", avatar="SV"),
]


# Hardcoded "logged in" user. Change this id to simulate logging in as
# someone else, useful for exercising notification flows.
CURRENT_USER_ID = "demo_owner"


def org_name() -> str:
    """Display name of the demo organisation, set by DEMO_ORG_NAME."""
    return get_settings().demo_org_name


def org_slug() -> str:
    """URL-safe handle of the demo organisation, set by DEMO_ORG_SLUG."""
    return get_settings().demo_org_slug


def get_current_user() -> Member:
    return next(member for member in MEMBERS if member.id == CURRENT_USER_ID)


def find_member(query: str) -> list[Member]:
    """Search members by name substring, case-insensitive.

    Empty query returns everyone, so the autocomplete UI can show the full
    list when the field is focused but empty.
    """
    needle = query.strip().lower()
    if not needle:
        return list(MEMBERS)
    return [member for member in MEMBERS if needle in member.name.lower()]


def get_member(member_id: str) -> Member | None:
    return next((member for member in MEMBERS if member.id == member_id), None)
