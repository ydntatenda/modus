"""Stored role redesigns and workshop kits."""
from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db import OrgArtifactRow


async def get_artifact(session: AsyncSession, kind: str, subject_id: str) -> OrgArtifactRow | None:
    stmt = select(OrgArtifactRow).where(
        OrgArtifactRow.kind == kind, OrgArtifactRow.subject_id == subject_id
    )
    return (await session.execute(stmt)).scalars().first()


async def list_artifacts(session: AsyncSession, kind: str) -> list[OrgArtifactRow]:
    stmt = select(OrgArtifactRow).where(OrgArtifactRow.kind == kind)
    return list((await session.execute(stmt)).scalars().all())


async def upsert_artifact(
    session: AsyncSession,
    *,
    kind: str,
    subject_id: str,
    inputs_hash: str,
    content: dict,
    created_by: str | None,
) -> OrgArtifactRow:
    row = await get_artifact(session, kind, subject_id)
    if row is None:
        row = OrgArtifactRow(kind=kind, subject_id=subject_id)
        session.add(row)
    row.inputs_hash = inputs_hash
    row.content = content
    row.created_by = created_by
    await session.commit()
    await session.refresh(row)
    return row


async def delete_artifacts_for_subject(session: AsyncSession, subject_id: str) -> None:
    await session.execute(delete(OrgArtifactRow).where(OrgArtifactRow.subject_id == subject_id))
    await session.commit()
