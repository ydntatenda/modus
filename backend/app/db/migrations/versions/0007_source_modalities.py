"""Widen the source modality check for v2 capture.

Revision ID: 0007_source_modalities
Revises: 0006_ownership
Create Date: 2026-11-28

Capture now reads spreadsheets, photos of paper, email exports and web
links as their own modalities. Uploaded audio and video files keep
riding the existing voice and screen modalities, so no other column
changes. Existing rows already satisfy the wider check.
"""
from alembic import op

revision = "0007_source_modalities"
down_revision = "0006_ownership"
branch_labels = None
depends_on = None

_NEW = (
    "modality IN ('text','voice','screen','document','spreadsheet',"
    "'image','email','chat','url','connector')"
)
_OLD = "modality IN ('text','voice','screen','document','chat','connector')"


def upgrade() -> None:
    op.drop_constraint("ck_sources_modality", "workflow_sources", type_="check")
    op.create_check_constraint("ck_sources_modality", "workflow_sources", _NEW)


def downgrade() -> None:
    op.execute(
        "DELETE FROM workflow_sources "
        "WHERE modality IN ('spreadsheet','image','email','url')"
    )
    op.drop_constraint("ck_sources_modality", "workflow_sources", type_="check")
    op.create_check_constraint("ck_sources_modality", "workflow_sources", _OLD)
