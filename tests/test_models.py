from packages.core.models.base import Base
from packages.core.models import entities  # noqa: F401


def test_all_tables_registered() -> None:
    expected = {
        "country", "person", "party", "body", "term", "bill", "sponsorship",
        "ballot_measure", "endorsement", "vote_event", "vote_cast",
        "statement", "axis", "stance", "score",
    }
    assert expected <= set(Base.metadata.tables.keys())


def test_vote_cast_has_composite_primary_key() -> None:
    pk_cols = {c.name for c in Base.metadata.tables["vote_cast"].primary_key.columns}
    assert pk_cols == {"vote_event_id", "person_id"}
