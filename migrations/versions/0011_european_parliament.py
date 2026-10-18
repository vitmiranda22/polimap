"""seed the European Union + European Parliament body

Revision ID: 0011
Revises: 0010
Create Date: 2026-10-17

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

EU_COUNTRY_ID = "00000000-0000-0000-0000-000000000011"
EP_ID = "00000000-0000-0000-0000-000000000006"


def upgrade() -> None:
    # a "country" row only because body.country_id is required; MEPs keep their
    # own country, so the EU never shows up as a country card (no people)
    op.execute(f"INSERT INTO country (id, iso2, name) VALUES ('{EU_COUNTRY_ID}', 'EU', 'European Union') ON CONFLICT (iso2) DO NOTHING")
    op.execute(
        f"INSERT INTO body (id, country_id, name, level) "
        f"SELECT '{EP_ID}', id, 'European Parliament', 'supranational' FROM country WHERE iso2 = 'EU'"
    )


def downgrade() -> None:
    op.execute(f"DELETE FROM body WHERE id = '{EP_ID}'")
