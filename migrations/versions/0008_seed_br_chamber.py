"""seed Brazil + its Chamber of Deputies body

Revision ID: 0008
Revises: 0007
Create Date: 2026-10-17

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BR_COUNTRY_ID = "00000000-0000-0000-0000-000000000010"
BR_CHAMBER_ID = "00000000-0000-0000-0000-000000000005"


def upgrade() -> None:
    # the worldwide import may already have created Brazil; reuse that row
    op.execute(
        f"INSERT INTO country (id, iso2, name) VALUES ('{BR_COUNTRY_ID}', 'BR', 'Brazil') ON CONFLICT (iso2) DO NOTHING"
    )
    op.execute(
        f"INSERT INTO body (id, country_id, name, level) "
        f"SELECT '{BR_CHAMBER_ID}', id, 'Brazil Chamber of Deputies', 'national' FROM country WHERE iso2 = 'BR'"
    )


def downgrade() -> None:
    op.execute(f"DELETE FROM body WHERE id = '{BR_CHAMBER_ID}'")
