"""country.continent (from Wikidata P30)

Revision ID: 0021
Revises: 0020
Create Date: 2026-10-18

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0021"
down_revision: Union[str, None] = "0020"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("country", sa.Column("continent", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("country", "continent")
