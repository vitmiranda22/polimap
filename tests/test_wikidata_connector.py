import json
from datetime import date
from pathlib import Path

from packages.core.schemas.canonical import CanonicalParty, CanonicalPerson, CanonicalTerm
from packages.ingest.connectors.base import RawRecord
from packages.ingest.connectors.wikidata import WikidataConnector

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> RawRecord:
    return RawRecord(json.loads((FIXTURES / name).read_text(encoding="utf-8")))


def test_normalize_full_record() -> None:
    connector = WikidataConnector()
    entities = connector.normalize(_load("wikidata_person.json"))

    person = next(e for e in entities if isinstance(e, CanonicalPerson))
    assert person.full_name == "Chris Murphy"
    assert person.wikidata_qid == "Q1077594"
    assert person.birth_date == date(1973, 8, 3)
    assert person.source_ids == {"bioguide": "M001169"}
    assert person.photo_url is not None

    party = next(e for e in entities if isinstance(e, CanonicalParty))
    assert party.name == "Democratic Party"

    term = next(e for e in entities if isinstance(e, CanonicalTerm))
    assert term.chamber == "Senate"
    assert term.start_date == date(2013, 1, 3)
    assert term.party_name == "Democratic Party"


def test_normalize_handles_missing_optional_fields() -> None:
    connector = WikidataConnector()
    entities = connector.normalize(_load("wikidata_person_minimal.json"))

    assert len(entities) == 2
    person = next(e for e in entities if isinstance(e, CanonicalPerson))
    assert person.full_name == "Joseph M. Belford"
    assert person.birth_date is None
    assert person.photo_url is None

    term = next(e for e in entities if isinstance(e, CanonicalTerm))
    assert term.chamber == "House"
    assert term.start_date is None
    assert term.party_name is None


def test_normalize_president_without_bioguide() -> None:
    raw = RawRecord(
        {
            "person": {"type": "uri", "value": "http://www.wikidata.org/entity/Q22686"},
            "personLabel": {"type": "literal", "value": "Donald Trump"},
            "position": {"type": "uri", "value": "http://www.wikidata.org/entity/Q11696"},
            "start": {"type": "literal", "value": "2025-01-20T00:00:00Z"},
        }
    )
    entities = WikidataConnector().normalize(raw)

    person = next(e for e in entities if isinstance(e, CanonicalPerson))
    assert person.source_ids == {}
    term = next(e for e in entities if isinstance(e, CanonicalTerm))
    assert (term.chamber, term.role) == ("Executive", "head_of_state")
    assert term.start_date == date(2025, 1, 20) and term.end_date is None


def test_normalize_handles_unknown_value_dob() -> None:
    """Wikidata represents an 'unknown value' date as a blank-node URI binding,
    not a date literal — must not crash trying to parse it as a date.
    """
    connector = WikidataConnector()
    entities = connector.normalize(_load("wikidata_person_unknown_dob.json"))

    person = next(e for e in entities if isinstance(e, CanonicalPerson))
    assert person.full_name == "Samuel Dickens"
    assert person.birth_date is None
