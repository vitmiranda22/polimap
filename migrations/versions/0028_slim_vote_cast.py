"""slim vote_cast: drop absences and the index the primary key already covers

Revision ID: 0028
Revises: 0027
Create Date: 2026-10-19

Absent votes place no one and aren't shown (7M of 61M rows); importers stop
storing them (repository.bulk_upsert_vote_casts). The primary key starts with
vote_event_id, so lookups by vote use it and ix_vote_cast_event is redundant.
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0028"
down_revision: Union[str, None] = "0027"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_vote_cast_event")
    op.execute("DELETE FROM vote_cast WHERE option = 'absent'")


def downgrade() -> None:
    op.execute("CREATE INDEX ix_vote_cast_event ON vote_cast (vote_event_id)")  # deleted absences don't come back
