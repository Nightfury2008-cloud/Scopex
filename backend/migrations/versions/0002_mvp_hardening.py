"""MVP hardening: finding notes, audit hash chain, import records, dedupe constraint.

Revision ID: 0002_mvp_hardening
Revises: 0001_initial
Create Date: 2026-12-14
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision = "0002_mvp_hardening"
down_revision = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        DELETE FROM findings
        WHERE id NOT IN (
            SELECT MIN(id) FROM findings GROUP BY assessment_id, dedupe_key
        )
        """
    )
    with op.batch_alter_table("findings") as batch:
        batch.add_column(sa.Column("notes", sa.Text(), server_default="", nullable=False))
        batch.create_unique_constraint(
            "uq_finding_assessment_dedupe", ["assessment_id", "dedupe_key"]
        )
    with op.batch_alter_table("audit_events") as batch:
        batch.add_column(
            sa.Column("prev_hash", sa.String(length=64), server_default="", nullable=False)
        )
        batch.add_column(
            sa.Column("event_hash", sa.String(length=64), server_default="", nullable=False)
        )
        batch.create_index("ix_audit_events_event_hash", ["event_hash"])
    op.create_table(
        "import_records",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("assessment_id", sa.String(length=32), nullable=False),
        sa.Column("evidence_id", sa.String(length=32), nullable=True),
        sa.Column("import_kind", sa.String(length=20), nullable=False),
        sa.Column("filename", sa.String(length=200), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("normalized_json", sa.Text(), nullable=False),
        sa.Column("findings_created", sa.Integer(), nullable=False),
        sa.Column("duplicates_skipped", sa.Integer(), nullable=False),
        sa.Column("scope_filtered", sa.Integer(), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["assessment_id"], ["assessments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_import_records_assessment_id", "import_records", ["assessment_id"])


def downgrade() -> None:
    op.drop_table("import_records")
    with op.batch_alter_table("audit_events") as batch:
        batch.drop_index("ix_audit_events_event_hash")
        batch.drop_column("event_hash")
        batch.drop_column("prev_hash")
    with op.batch_alter_table("findings") as batch:
        batch.drop_constraint("uq_finding_assessment_dedupe", type_="unique")
        batch.drop_column("notes")
