"""seed the Brazil Federal Senate body

Revision ID: 0018
Revises: 0017
Create Date: 2026-10-17

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0018"
down_revision: Union[str, None] = "0017"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BR_SENATE_ID = "00000000-0000-0000-0000-000000000013"


def upgrade() -> None:
    op.execute("INSERT INTO country (id, iso2, name) VALUES (gen_random_uuid(), 'BR', 'Brazil') ON CONFLICT (iso2) DO NOTHING")
    op.execute(
        f"INSERT INTO body (id, country_id, name, level) "
        f"SELECT '{BR_SENATE_ID}', id, 'Brazil Federal Senate', 'national' FROM country WHERE iso2 = 'BR'"
    )


def downgrade() -> None:
    op.execute(f"DELETE FROM body WHERE id = '{BR_SENATE_ID}'")
