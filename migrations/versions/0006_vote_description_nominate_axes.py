"""vote_event.description + DW-NOMINATE axes

Revision ID: 0006
Revises: 0005
Create Date: 2026-10-17

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NOMINATE_DIM1 = "00000000-0000-0000-0000-000000000101"
NOMINATE_DIM2 = "00000000-0000-0000-0000-000000000102"


def upgrade() -> None:
    op.add_column("vote_event", sa.Column("description", sa.Text(), nullable=True))
    op.execute(
        f"""INSERT INTO axis (id, key, label, negative_pole, positive_pole, description) VALUES
        ('{NOMINATE_DIM1}', 'nominate_dim1', 'Liberal / conservative', 'Liberal', 'Conservative',
         'DW-NOMINATE first dimension (Voteview), estimated from all roll-call votes. Largely tracks party.'),
        ('{NOMINATE_DIM2}', 'nominate_dim2', 'Second voting dimension', 'Low', 'High',
         'DW-NOMINATE second dimension (Voteview): splits within parties beyond left/right. Not an authoritarian/libertarian scale.')"""
    )


def downgrade() -> None:
    op.execute(f"DELETE FROM axis WHERE id IN ('{NOMINATE_DIM1}', '{NOMINATE_DIM2}')")
    op.drop_column("vote_event", "description")
