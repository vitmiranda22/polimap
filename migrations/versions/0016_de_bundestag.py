"""seed the German Bundestag body

Revision ID: 0016
Revises: 0015
Create Date: 2026-10-17

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0016"
down_revision: Union[str, None] = "0015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DE_BUNDESTAG_ID = "00000000-0000-0000-0000-000000000009"


def upgrade() -> None:
    op.execute("INSERT INTO country (id, iso2, name) VALUES (gen_random_uuid(), 'DE', 'Germany') ON CONFLICT (iso2) DO NOTHING")
    op.execute(
        f"INSERT INTO body (id, country_id, name, level) "
        f"SELECT '{DE_BUNDESTAG_ID}', id, 'German Bundestag', 'national' FROM country WHERE iso2 = 'DE'"
    )


def downgrade() -> None:
    op.execute(f"DELETE FROM body WHERE id = '{DE_BUNDESTAG_ID}'")
