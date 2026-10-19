"""seed Poland, Czechia, Norway, Denmark, Finland, Ireland, Switzerland, Austria, Portugal and Ukraine's lower houses

Revision ID: 0027
Revises: 0026
Create Date: 2026-10-19

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0027"
down_revision: Union[str, None] = "0026"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BODIES = [  # (id suffix, iso2, country, body name)
    ("022", "PL", "Poland", "Poland Sejm"),
    ("023", "CZ", "Czechia", "Czech Chamber of Deputies"),
    ("024", "NO", "Norway", "Norway Storting"),
    ("025", "DK", "Denmark", "Denmark Folketing"),
    ("026", "FI", "Finland", "Finland Eduskunta"),
    ("027", "IE", "Ireland", "Ireland Dáil"),
    ("028", "CH", "Switzerland", "Swiss National Council"),
    ("029", "AT", "Austria", "Austria National Council"),
    ("030", "PT", "Portugal", "Portugal Assembly of the Republic"),
    ("031", "UA", "Ukraine", "Ukraine Verkhovna Rada"),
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
