"""seed US Executive body (president, vice president)

Revision ID: 0005
Revises: 0004
Create Date: 2026-10-17

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

US_EXECUTIVE_ID = "00000000-0000-0000-0000-000000000004"


def upgrade() -> None:
    op.execute(
        f"INSERT INTO body (id, country_id, name, level) VALUES "
        f"('{US_EXECUTIVE_ID}', '00000000-0000-0000-0000-000000000001', 'US Executive', 'national')"
    )


def downgrade() -> None:
    op.execute(f"DELETE FROM body WHERE id = '{US_EXECUTIVE_ID}'")
