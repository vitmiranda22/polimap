"""term.start_date nullable (Wikidata often lacks a start-date qualifier)

Revision ID: 0003
Revises: 0002
Create Date: 2026-10-17

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column("term", "start_date", nullable=True)


def downgrade() -> None:
    op.alter_column("term", "start_date", nullable=False)
