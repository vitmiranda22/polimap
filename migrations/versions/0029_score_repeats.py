"""score: drop rows that only repeat the previous value of their series

Revision ID: 0029
Revises: 0028
Create Date: 2026-10-19

Monthly reruns appended unchanged values (830k of 1.95M rows). Only a repeat
of the immediately preceding value in the same series is dropped (A, B, A keeps
all three), so every change and when it happened stays; insert_scores no longer
adds such repeats.
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0029"
down_revision: Union[str, None] = "0028"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SERIES = r"regexp_replace(model_version, '-\d{4}-\d{2}$', '')"


def upgrade() -> None:
    op.execute(f"""
        DELETE FROM score WHERE id IN (
            SELECT id FROM (
                SELECT id, value, lag(value) OVER (PARTITION BY person_id, axis_id, method, {SERIES} ORDER BY computed_at, id) AS prev
                FROM score) s
            WHERE prev IS NOT NULL AND abs(prev - value) <= 1e-9)""")


def downgrade() -> None:
    pass  # the repeats carried no information
