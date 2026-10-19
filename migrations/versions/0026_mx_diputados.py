"""seed Mexico's Chamber of Deputies

Revision ID: 0026
Revises: 0025
Create Date: 2026-10-18

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0026"
down_revision: Union[str, None] = "0025"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

MX_DIPUTADOS_ID = "00000000-0000-0000-0000-000000000021"


def upgrade() -> None:
    op.execute("INSERT INTO country (id, iso2, name) VALUES (gen_random_uuid(), 'MX', 'Mexico') ON CONFLICT (iso2) DO NOTHING")
    op.execute(
        f"INSERT INTO body (id, country_id, name, level) "
        f"SELECT '{MX_DIPUTADOS_ID}', id, 'Mexico Chamber of Deputies', 'national' FROM country WHERE iso2 = 'MX'"
    )


def downgrade() -> None:
    op.execute(f"DELETE FROM body WHERE id = '{MX_DIPUTADOS_ID}'")
