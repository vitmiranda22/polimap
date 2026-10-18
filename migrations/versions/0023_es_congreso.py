"""seed the Spain Congress of Deputies body

Revision ID: 0023
Revises: 0022
Create Date: 2026-10-17

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0023"
down_revision: Union[str, None] = "0022"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ES_CONGRESO_ID = "00000000-0000-0000-0000-000000000014"


def upgrade() -> None:
    op.execute("INSERT INTO country (id, iso2, name) VALUES (gen_random_uuid(), 'ES', 'Spain') ON CONFLICT (iso2) DO NOTHING")
    op.execute(
        f"INSERT INTO body (id, country_id, name, level) "
        f"SELECT '{ES_CONGRESO_ID}', id, 'Spain Congress of Deputies', 'national' FROM country WHERE iso2 = 'ES'"
    )


def downgrade() -> None:
    op.execute(f"DELETE FROM body WHERE id = '{ES_CONGRESO_ID}'")
