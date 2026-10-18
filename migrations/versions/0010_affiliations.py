"""person.party_id/office (every politician, from Wikidata), party alignment, estimate axis

Revision ID: 0010
Revises: 0009
Create Date: 2026-10-17

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: Union[str, None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

LEFT_RIGHT_AXIS = "00000000-0000-0000-0000-000000000105"
AUTHORITY_AXIS = "00000000-0000-0000-0000-000000000106"


def upgrade() -> None:
    # current party and most recent office for people who have no term rows
    # (most of the worldwide import); terms stay the detailed record
    op.add_column("person", sa.Column("party_id", sa.Uuid(), sa.ForeignKey("party.id"), nullable=True))
    op.add_column("person", sa.Column("office", sa.Text(), nullable=True))
    op.create_index("ix_person_party", "person", ["party_id"])
    op.add_column("party", sa.Column("position", sa.Numeric(), nullable=True))  # -1 left .. +1 right
    op.add_column("party", sa.Column("position_basis", sa.Text(), nullable=True))  # e.g. "alignment: centre-left"
    op.add_column("party", sa.Column("authority", sa.Numeric(), nullable=True))  # -1 libertarian .. +1 authoritarian
    op.create_index("ux_party_wikidata_qid", "party", ["wikidata_qid"], unique=True,
                    postgresql_where=sa.text("wikidata_qid IS NOT NULL"))
    # the one compass every politician is shown on, same labels in every country
    op.execute(
        f"""INSERT INTO axis (id, key, label, negative_pole, positive_pole, description) VALUES
        ('{LEFT_RIGHT_AXIS}', 'left_right', 'Left / right (estimated)', 'Liberal Left', 'Conservative Right',
         'Estimated from party (its members'' votes, stated alignment, else its ideologies) or the person''s own recorded ideology, for politicians without a voting record.'),
        ('{AUTHORITY_AXIS}', 'authority', 'Libertarian / authoritarian (estimated)', 'More Libertarian', 'More Authoritarian',
         'Estimated from the ideologies of the person''s party, or their own, as recorded on Wikidata.')"""
    )


def downgrade() -> None:
    op.execute(f"DELETE FROM axis WHERE id IN ('{LEFT_RIGHT_AXIS}', '{AUTHORITY_AXIS}')")
    op.drop_index("ux_party_wikidata_qid", "party")
    op.drop_column("party", "authority")
    op.drop_column("party", "position_basis")
    op.drop_column("party", "position")
    op.drop_index("ix_person_party", "person")
    op.drop_column("person", "office")
    op.drop_column("person", "party_id")
