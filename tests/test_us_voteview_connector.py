import json
from datetime import date
from pathlib import Path

from packages.core.schemas.canonical import CanonicalVoteCast, CanonicalVoteEvent
from packages.ingest.connectors.base import RawRecord
from packages.ingest.connectors.us_voteview import USVoteviewConnector

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> RawRecord:
    return RawRecord(json.loads((FIXTURES / name).read_text(encoding="utf-8")))


def test_normalize_yea_vote() -> None:
    connector = USVoteviewConnector()
    entities = connector.normalize(_load("voteview_record.json"))

    event = next(e for e in entities if isinstance(e, CanonicalVoteEvent))
    assert event.external_id == "H119-2"
    assert event.date == date(2025, 1, 3)
    assert event.bill_external_id == "HRES5"
    assert event.result == "Passed"

    cast = next(e for e in entities if isinstance(e, CanonicalVoteCast))
    assert cast.vote_event_external_id == "H119-2"
    assert cast.person_bioguide_id == "R000575"
    assert cast.option == "yes"


def test_normalize_nay_vote_with_no_bill() -> None:
    connector = USVoteviewConnector()
    entities = connector.normalize(_load("voteview_record_nay.json"))

    event = next(e for e in entities if isinstance(e, CanonicalVoteEvent))
    assert event.bill_external_id is None  # empty string in source -> None

    cast = next(e for e in entities if isinstance(e, CanonicalVoteCast))
    assert cast.option == "no"


def test_normalize_president_position() -> None:
    raw = _load("voteview_record.json")
    raw["member"] = {"chamber": "President", "icpsr": "99912", "bioguide_id": "", "bioname": "TRUMP, Donald John"}
    raw["rollcall"]["vote_desc"] = "Adopting the Rules of the House"

    event, cast = USVoteviewConnector().normalize(raw)
    assert cast.president is True
    assert cast.person_bioguide_id is None
    assert event.description == "Adopting the Rules of the House"


def test_normalize_float_formatted_ids() -> None:
    """Older Voteview files write IDs and codes as floats ("1.0", "6.0")."""
    raw = _load("voteview_record_nay.json")
    raw["vote"].update(rollnumber="1.0", icpsr="14873.0", cast_code="6.0")

    event, cast = USVoteviewConnector().normalize(raw)
    assert event.external_id == "H119-1"
    assert event.roll_number == 1
    assert cast.option == "no"  # not silently "absent"


def test_cast_code_map_covers_not_voting() -> None:
    from packages.ingest.connectors.us_voteview import _CAST_CODE_MAP

    assert _CAST_CODE_MAP["9"] == "absent"
    assert _CAST_CODE_MAP["7"] == "abstain"
