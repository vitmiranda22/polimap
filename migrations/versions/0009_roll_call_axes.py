"""axes for our own roll-call scaling (legislatures without DW-NOMINATE)

Revision ID: 0009
Revises: 0008
Create Date: 2026-10-17

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DIM1 = "00000000-0000-0000-0000-000000000103"
DIM2 = "00000000-0000-0000-0000-000000000104"


def upgrade() -> None:
    op.execute(
        f"""INSERT INTO axis (id, key, label, negative_pole, positive_pole, description) VALUES
        ('{DIM1}', 'roll_call_dim1', 'Left / right (from votes)', 'Left', 'Right',
         'First dimension of Polimap''s roll-call scaling (packages/scoring/votes), per legislature. Largely tracks government vs opposition.'),
        ('{DIM2}', 'roll_call_dim2', 'Second voting dimension', 'Low', 'High',
         'Second dimension of the same scaling: splits within blocs. Not an authoritarian/libertarian scale.')"""
    )


def downgrade() -> None:
    op.execute(f"DELETE FROM axis WHERE id IN ('{DIM1}', '{DIM2}')")
