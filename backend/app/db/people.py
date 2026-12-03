"""Team member CRUD."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db import TeamMemberRow
from app.models.people import CONSENT_NOTE, Profile, TeamMember


def to_team_member(row: TeamMemberRow) -> TeamMember:
    return TeamMember(
        id=str(row.id),
        profile=Profile.model_validate(row.profile),
        source=row.source,  # type: ignore[arg-type]
        redacted=row.redacted,
        consent_note=CONSENT_NOTE,
        created_at=row.created_at.isoformat() if row.created_at else None,
    )


async def list_members(session: AsyncSession) -> list[TeamMemberRow]:
    stmt = select(TeamMemberRow).order_by(TeamMemberRow.created_at.asc())
    return list((await session.execute(stmt)).scalars().all())


async def get_member_row(session: AsyncSession, member_id: str) -> TeamMemberRow | None:
    try:
        key = UUID(member_id)
    except ValueError:
        return None
    return await session.get(TeamMemberRow, key)


async def create_member(
    session: AsyncSession,
    *,
    profile: Profile,
    source: str,
    redacted: bool,
    created_by: str | None,
) -> TeamMemberRow:
    row = TeamMemberRow(
        name=profile.name,
        profile=profile.model_dump(mode="json"),
        source=source,
        redacted=redacted,
        consent_given_at=datetime.now(timezone.utc),
        created_by=created_by,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


async def update_member_profile(
    session: AsyncSession, row: TeamMemberRow, profile: Profile
) -> TeamMemberRow:
    row.profile = profile.model_dump(mode="json")
    row.name = profile.name
    await session.commit()
    await session.refresh(row)
    return row


async def delete_member_row(session: AsyncSession, row: TeamMemberRow) -> None:
    await session.delete(row)
    await session.commit()
