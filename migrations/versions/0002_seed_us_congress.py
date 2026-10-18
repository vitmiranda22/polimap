"""seed US country + House/Senate bodies

Revision ID: 0002
Revises: 0001
Create Date: 2026-10-17

"""
import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

US_COUNTRY_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
US_HOUSE_ID = uuid.UUID("00000000-0000-0000-0000-000000000002")
US_SENATE_ID = uuid.UUID("00000000-0000-0000-0000-000000000003")


def upgrade() -> None:
    country = sa.table(
        "country",
        sa.column("id", sa.Uuid()),
        sa.column("iso2", sa.String()),
        sa.column("name", sa.String()),
        sa.column("legislature_type", sa.String()),
    )
    body = sa.table(
        "body",
        sa.column("id", sa.Uuid()),
        sa.column("country_id", sa.Uuid()),
        sa.column("name", sa.String()),
        sa.column("level", sa.String()),
    )

    op.bulk_insert(
        country,
        [{"id": US_COUNTRY_ID, "iso2": "US", "name": "United States", "legislature_type": "bicameral"}],
    )
    op.bulk_insert(
        body,
        [
            {"id": US_HOUSE_ID, "country_id": US_COUNTRY_ID, "name": "US House", "level": "national"},
            {"id": US_SENATE_ID, "country_id": US_COUNTRY_ID, "name": "US Senate", "level": "national"},
        ],
    )


def downgrade() -> None:
    op.execute(f"DELETE FROM body WHERE id IN ('{US_HOUSE_ID}', '{US_SENATE_ID}')")
    op.execute(f"DELETE FROM country WHERE id = '{US_COUNTRY_ID}'")
