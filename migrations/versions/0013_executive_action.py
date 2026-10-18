"""executive_action: executive orders and proclamations a head of state signed

Revision ID: 0013
Revises: 0012
Create Date: 2026-10-17

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: Union[str, None] = "0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "executive_action",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("person_id", sa.Uuid(), sa.ForeignKey("person.id"), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),  # executive_order | proclamation
        sa.Column("number", sa.Text(), nullable=True),  # "EO 14435" / "Proc. 10998"
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("signing_date", sa.Date(), nullable=False),
        sa.Column("url", sa.Text(), nullable=True),
        sa.Column("source_id", sa.Text(), nullable=False, unique=True),  # Federal Register document number
    )
    op.create_index("ix_executive_action_person", "executive_action", ["person_id", "signing_date"])


def downgrade() -> None:
    op.drop_table("executive_action")
