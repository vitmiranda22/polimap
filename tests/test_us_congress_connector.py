import json
from datetime import date
from pathlib import Path

from packages.core.schemas.canonical import CanonicalBill, CanonicalSponsorship
from packages.ingest.connectors.base import RawRecord
from packages.ingest.connectors.us_congress import USCongressConnector

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> RawRecord:
    return RawRecord(json.loads((FIXTURES / name).read_text(encoding="utf-8")))


def test_normalize_full_bill() -> None:
    connector = USCongressConnector()
    entities = connector.normalize(_load("congress_bill.json"))

    bill = next(e for e in entities if isinstance(e, CanonicalBill))
    assert bill.external_id == "hr1234-119"
    assert bill.introduced_date == date(2025, 2, 10)
    assert bill.status == "Referred to the Subcommittee on Oversight."
    assert bill.summary == "This bill directs a federal study on the feasibility of a thing."

    sponsorships = [e for e in entities if isinstance(e, CanonicalSponsorship)]
    assert len(sponsorships) == 3
    sponsor = next(s for s in sponsorships if s.kind == "sponsor")
    assert sponsor.person_bioguide_id == "M001169"
    cosponsor_ids = {s.person_bioguide_id for s in sponsorships if s.kind == "cosponsor"}
    assert cosponsor_ids == {"G000555", "C000127"}


def test_normalize_law_list_item() -> None:
    raw = RawRecord(
        {
            "congress": 119, "type": "S", "number": "2403", "title": "Retire through Ownership Act",
            "latestAction": {"actionDate": "2026-10-15", "text": "Became Public Law No: 119-124."},
            "laws": [{"number": "119-124", "type": "Public Law"}],
            "url": "https://api.congress.gov/v3/bill/119/s/2403?format=json",
        }
    )
    [bill] = USCongressConnector().normalize(raw)
    assert isinstance(bill, CanonicalBill)
    assert bill.chamber == "Senate"
    assert bill.enacted_date == date(2026, 10, 15)
    assert bill.source_ids["law_number"] == "119-124"
    assert bill.full_text_url == "https://www.congress.gov/bill/119th-congress/senate-bill/2403"


def test_normalize_null_latest_action() -> None:
    raw = RawRecord({"congress": 100, "type": "HR", "number": "7", "title": "A bill.", "latestAction": None})
    [bill] = USCongressConnector().normalize(raw)
    assert isinstance(bill, CanonicalBill)
    assert bill.status is None


def test_web_url_ordinals() -> None:
    from packages.ingest.connectors.us_congress import web_url

    assert web_url(101, "HR", "1") == "https://www.congress.gov/bill/101st-congress/house-bill/1"
    assert web_url(112, "HJRES", "5") == "https://www.congress.gov/bill/112th-congress/house-joint-resolution/5"
    assert web_url(93, "SCONRES", "2") == "https://www.congress.gov/bill/93rd-congress/senate-concurrent-resolution/2"


def test_normalize_bill_without_sponsors_or_summary() -> None:
    connector = USCongressConnector()
    entities = connector.normalize(_load("congress_bill_minimal.json"))

    assert len(entities) == 1
    bill = entities[0]
    assert isinstance(bill, CanonicalBill)
    assert bill.external_id == "s42-119"
    assert bill.introduced_date is None
    assert bill.summary is None
