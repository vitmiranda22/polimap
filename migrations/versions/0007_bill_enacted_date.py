"""bill.enacted_date (laws signed during a president's term)

Revision ID: 0007
Revises: 0006
Create Date: 2026-10-17

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: Union[str, None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("bill", sa.Column("enacted_date", sa.Date(), nullable=True))
    op.create_index("ix_bill_enacted_date", "bill", ["enacted_date"])


def downgrade() -> None:
    op.drop_index("ix_bill_enacted_date", "bill")
    op.drop_column("bill", "enacted_date")
