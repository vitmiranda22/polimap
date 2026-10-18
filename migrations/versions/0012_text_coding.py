"""text_coding: what voting YES on a roll call (or signing a law) means for
government control, coded once per distinct text

Revision ID: 0012
Revises: 0011
Create Date: 2026-10-17

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: Union[str, None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # keyed by md5 of the text (vote_event description/question, bill title):
    # 110k roll calls share far fewer distinct texts, and reruns skip what's coded
    op.create_table(
        "text_coding",
        sa.Column("text_md5", sa.Text(), primary_key=True),
        sa.Column("authority", sa.Numeric(), nullable=True),  # YES = -1 less .. +1 more government control; NULL = not about that
        sa.Column("model_version", sa.Text(), nullable=False),
        sa.Column("coded_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("text_coding")
