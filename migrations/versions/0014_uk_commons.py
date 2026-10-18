"""seed the UK House of Commons body

Revision ID: 0014
Revises: 0013
Create Date: 2026-10-17

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0014"
down_revision: Union[str, None] = "0013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UK_COMMONS_ID = "00000000-0000-0000-0000-000000000007"


def upgrade() -> None:
    op.execute("INSERT INTO country (id, iso2, name) VALUES (gen_random_uuid(), 'GB', 'United Kingdom') ON CONFLICT (iso2) DO NOTHING")
    op.execute(
        f"INSERT INTO body (id, country_id, name, level) "
        f"SELECT '{UK_COMMONS_ID}', id, 'UK House of Commons', 'national' FROM country WHERE iso2 = 'GB'"
    )


def downgrade() -> None:
    op.execute(f"DELETE FROM body WHERE id = '{UK_COMMONS_ID}'")
