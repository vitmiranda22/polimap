"""seed Sweden, Netherlands, Italy, Chile, Argentina and Australia's lower houses

Revision ID: 0025
Revises: 0024
Create Date: 2026-10-18

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0025"
down_revision: Union[str, None] = "0024"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BODIES = [  # (id suffix, iso2, country, body name)
    ("015", "SE", "Sweden", "Sweden Riksdag"),
    ("016", "NL", "Netherlands", "Netherlands House of Representatives"),
    ("017", "IT", "Italy", "Italy Chamber of Deputies"),
    ("018", "CL", "Chile", "Chile Chamber of Deputies"),
    ("019", "AR", "Argentina", "Argentina Chamber of Deputies"),
    ("020", "AU", "Australia", "Australia House of Representatives"),
]


def upgrade() -> None:
    for suffix, iso, country, name in BODIES:
        op.execute(f"INSERT INTO country (id, iso2, name) VALUES (gen_random_uuid(), '{iso}', '{country}') ON CONFLICT (iso2) DO NOTHING")
        op.execute(
            f"INSERT INTO body (id, country_id, name, level) "
            f"SELECT '00000000-0000-0000-0000-000000000{suffix}', id, '{name}', 'national' FROM country WHERE iso2 = '{iso}'"
        )


def downgrade() -> None:
    for suffix, *_ in BODIES:
        op.execute(f"DELETE FROM body WHERE id = '00000000-0000-0000-0000-000000000{suffix}'")
