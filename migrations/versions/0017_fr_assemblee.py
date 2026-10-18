"""seed the French National Assembly body

Revision ID: 0017
Revises: 0016
Create Date: 2026-10-17

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0017"
down_revision: Union[str, None] = "0016"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

FR_ASSEMBLEE_ID = "00000000-0000-0000-0000-000000000012"


def upgrade() -> None:
    op.execute("INSERT INTO country (id, iso2, name) VALUES (gen_random_uuid(), 'FR', 'France') ON CONFLICT (iso2) DO NOTHING")
    op.execute(
        f"INSERT INTO body (id, country_id, name, level) "
        f"SELECT '{FR_ASSEMBLEE_ID}', id, 'French National Assembly', 'national' FROM country WHERE iso2 = 'FR'"
    )


def downgrade() -> None:
    op.execute(f"DELETE FROM body WHERE id = '{FR_ASSEMBLEE_ID}'")
