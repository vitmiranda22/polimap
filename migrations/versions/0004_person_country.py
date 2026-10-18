"""person.country_id (citizenship) for country-first search of worldwide politicians

Revision ID: 0004
Revises: 0003
Create Date: 2026-10-17

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("person", sa.Column("country_id", sa.Uuid(), sa.ForeignKey("country.id"), nullable=True))
    op.create_index("ix_person_country", "person", ["country_id"])
    op.execute(
        "UPDATE person SET country_id = '00000000-0000-0000-0000-000000000001' "
        "WHERE source_ids ? 'bioguide'"
    )


def downgrade() -> None:
    op.drop_index("ix_person_country", "person")
    op.drop_column("person", "country_id")
