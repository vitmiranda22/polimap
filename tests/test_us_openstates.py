from datetime import date

from packages.ingest.connectors.us_openstates import chamber_name, parse_people

CSV = (
    "id,name,current_party,current_district,current_chamber,birth_date,image\n"
    "ocd-person/1,Scott Wiener,Democratic,11,upper,1970-05-11,https://x/wiener.jpg\n"
    "ocd-person/2,Jane Roe,Democratic-Farmer-Labor,3B,lower,1970,\n"
)


def test_parse_people() -> None:
    wiener, roe = parse_people("ca", CSV)
    assert wiener == {
        "source_id": "ocd-person/1",
        "full_name": "Scott Wiener",
        "birth_date": date(1970, 5, 11),
        "photo_url": "https://x/wiener.jpg",
        "party_name": "Democratic Party",  # normalized to the Wikidata label
        "body_name": "California Senate",
        "district": "11",
    }
    assert roe["birth_date"] is None  # year-only date
    assert roe["party_name"] == "Democratic-Farmer-Labor"  # unmapped labels kept
    assert roe["body_name"] == "California Assembly"
    assert roe["photo_url"] is None


def test_chamber_names() -> None:
    assert chamber_name("tx", "lower") == "Texas House"
    assert chamber_name("ne", "legislature") == "Nebraska Legislature"
    assert chamber_name("dc", "legislature") == "District of Columbia Council"
