"""Team members and generated org artefacts.

Revision ID: 0008_people_and_org_artifacts
Revises: 0007_source_modalities
Create Date: 2026-11-28

`team_members` holds one typed profile per person, with a consent
timestamp and whether contact details were redacted before a model read
the source. It has no contact columns by design.

`org_artifacts` holds role redesigns and workshop kits, one per subject,
with a hash of the inputs they were generated from.

Which people do which step is not a table: it lives on each step in the
workflow graph (`Step.assignees`), so the graph stays the source of truth.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008_people_and_org_artifacts"
down_revision = "0007_source_modalities"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "team_members",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("profile", postgresql.JSONB(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("redacted", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("consent_given_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint(
            "source IN ('cv','self_description','form')", name="ck_team_members_source"
        ),
    )
    op.create_table(
        "org_artifacts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("subject_id", sa.Text(), nullable=False),
        sa.Column("inputs_hash", sa.Text(), nullable=False),
        sa.Column("content", postgresql.JSONB(), nullable=False),
        sa.Column("created_by", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint("kind IN ('role_design','workshop_kit')", name="ck_org_artifacts_kind"),
        sa.UniqueConstraint("kind", "subject_id", name="uq_org_artifacts_kind_subject"),
    )


def downgrade() -> None:
    op.drop_table("org_artifacts")
    op.drop_table("team_members")
