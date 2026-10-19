"""suggestion: politicians readers say are missing; ip_hash on report and suggestion for rate limits

Revision ID: 0024
Revises: 0023
Create Date: 2026-10-18

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0024"
down_revision: Union[str, None] = "0023"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("report", sa.Column("ip_hash", sa.Text(), nullable=True))
    op.create_index("ix_report_ip_hash_created", "report", ["ip_hash", "created_at"])
    op.create_table(
        "suggestion",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("country", sa.Text(), nullable=True),  # free text as typed
        sa.Column("link", sa.Text(), nullable=True),  # Wikipedia / Wikidata / official page
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("contact", sa.Text(), nullable=True),
        # pending | found | listed | ambiguous | office_holder | not_politician | not_found | approved | rejected
        sa.Column("status", sa.Text(), nullable=False, server_default="pending"),
        sa.Column("wikidata_qid", sa.Text(), nullable=True),
        sa.Column("candidates", sa.JSON(), nullable=True),  # what the monthly check found, for the report
        sa.Column("person_id", sa.Uuid(), sa.ForeignKey("person.id", ondelete="SET NULL"), nullable=True),
        sa.Column("ip_hash", sa.Text(), nullable=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_suggestion_ip_hash_created", "suggestion", ["ip_hash", "created_at"])
    op.create_index("ix_suggestion_status", "suggestion", ["status"])


def downgrade() -> None:
    op.drop_table("suggestion")
    op.drop_index("ix_report_ip_hash_created", "report")
    op.drop_column("report", "ip_hash")
