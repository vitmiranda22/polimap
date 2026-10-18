"""Current members of every US state legislature (plus DC council and Puerto
Rico) from Open States' public bulk files: no API key, one small CSV per state.
"""
import csv
import io
from datetime import date

import httpx

BULK_URL = "https://data.openstates.org/people/current/{abbr}.csv"

STATES = {
    "al": "Alabama", "ak": "Alaska", "az": "Arizona", "ar": "Arkansas", "ca": "California",
    "co": "Colorado", "ct": "Connecticut", "de": "Delaware", "fl": "Florida", "ga": "Georgia",
    "hi": "Hawaii", "id": "Idaho", "il": "Illinois", "in": "Indiana", "ia": "Iowa",
    "ks": "Kansas", "ky": "Kentucky", "la": "Louisiana", "me": "Maine", "md": "Maryland",
    "ma": "Massachusetts", "mi": "Michigan", "mn": "Minnesota", "ms": "Mississippi",
    "mo": "Missouri", "mt": "Montana", "ne": "Nebraska", "nv": "Nevada", "nh": "New Hampshire",
    "nj": "New Jersey", "nm": "New Mexico", "ny": "New York", "nc": "North Carolina",
    "nd": "North Dakota", "oh": "Ohio", "ok": "Oklahoma", "or": "Oregon", "pa": "Pennsylvania",
    "ri": "Rhode Island", "sc": "South Carolina", "sd": "South Dakota", "tn": "Tennessee",
    "tx": "Texas", "ut": "Utah", "vt": "Vermont", "va": "Virginia", "wa": "Washington",
    "wv": "West Virginia", "wi": "Wisconsin", "wy": "Wyoming", "dc": "District of Columbia",
    "pr": "Puerto Rico",
}
_ASSEMBLY_STATES = {"ca", "nv", "nj", "ny", "wi"}  # lower chamber is called the Assembly

# Open States party labels -> the Wikidata labels already in the party table
_PARTY_NAMES = {
    "Democratic": "Democratic Party",
    "Republican": "Republican Party",
    "Independent": "independent politician",
}


def chamber_name(abbr: str, chamber: str) -> str:
    state = STATES[abbr]
    if chamber == "upper":
        return f"{state} Senate"
    if chamber == "lower":
        return f"{state} {'Assembly' if abbr in _ASSEMBLY_STATES else 'House'}"
    return f"{state} {'Council' if abbr == 'dc' else 'Legislature'}"


def parse_people(abbr: str, text: str) -> list[dict]:
    people = []
    for row in csv.DictReader(io.StringIO(text)):
        try:
            birth = date.fromisoformat(row["birth_date"]) if row["birth_date"] else None
        except ValueError:  # partial dates like "1970" or "1970-05"
            birth = None
        party = row["current_party"] or None
        people.append(
            {
                "source_id": row["id"],
                "full_name": row["name"],
                "birth_date": birth,
                "photo_url": row["image"] or None,
                "party_name": _PARTY_NAMES.get(party, party) if party else None,
                "body_name": chamber_name(abbr, row["current_chamber"]),
                "district": row["current_district"] or None,
            }
        )
    return people


def fetch_people() -> list[dict]:
    people = []
    with httpx.Client(timeout=60.0) as client:
        for abbr in STATES:
            response = client.get(BULK_URL.format(abbr=abbr))
            response.raise_for_status()
            people.extend(parse_people(abbr, response.text))
    return people
