"""seed the Canada House of Commons body

Revision ID: 0015
Revises: 0014
Create Date: 2026-10-17

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0015"
down_revision: Union[str, None] = "0014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CA_COMMONS_ID = "00000000-0000-0000-0000-000000000008"


def upgrade() -> None:
    op.execute("INSERT INTO country (id, iso2, name) VALUES (gen_random_uuid(), 'CA', 'Canada') ON CONFLICT (iso2) DO NOTHING")
    op.execute(
        f"INSERT INTO body (id, country_id, name, level) "
        f"SELECT '{CA_COMMONS_ID}', id, 'Canada House of Commons', 'national' FROM country WHERE iso2 = 'CA'"
    )


def downgrade() -> None:
    op.execute(f"DELETE FROM body WHERE id = '{CA_COMMONS_ID}'")
