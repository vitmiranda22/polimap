"""European Parliament roll-call votes since July 2019 (9th term onward),
from HowTheyVote.eu's open data export (github.com/HowTheyVote/data,
attribution required). One source covers MEPs from all 27 EU members (and
the UK until 2020).

shortcut: only main votes (the final vote on a text, ~2.5k) are loaded, not
the ~23k amendment and split votes (18M individual votes in all, too big for
the hosted database); load the rest if storage allows.
"""
import csv
import gzip
import io
from datetime import date, datetime

import httpx

from packages.ingest.connectors.br_camara import tidy_name

BASE = "https://github.com/HowTheyVote/data/releases/latest/download"
LEFT_GROUP = "GUE_NGL"  # The Left: anchors the left end of the scale
_POSITION = {"FOR": "yes", "AGAINST": "no", "ABSTENTION": "abstain", "DID_NOT_VOTE": "absent"}


def _rows(name: str):
    with httpx.stream("GET", f"{BASE}/{name}.csv.gz", follow_redirects=True, timeout=600.0) as r:
        r.raise_for_status()
        data = b"".join(r.iter_bytes())
    yield from csv.DictReader(io.TextIOWrapper(gzip.GzipFile(fileobj=io.BytesIO(data)), encoding="utf-8"))


def term_of(day: date) -> int:
    """EP term by date: the 9th began 2019-07-02, the 10th 2024-07-16."""
    return 10 if day >= date(2024, 7, 16) else 9


def fetch_members() -> list[dict]:
    """[{source_id, full_name, birth_date, photo_url, iso2}] plus their group terms."""
    iso2 = {r["code"]: r["iso_alpha_2"] for r in _rows("countries")}
    groups = {r["code"]: r["label"] for r in _rows("groups")}
    terms: dict[str, list[dict]] = {}
    for r in _rows("group_memberships"):
        terms.setdefault(r["member_id"], []).append(
            {"group": groups.get(r["group_code"], r["group_code"]), "group_code": r["group_code"], "term": int(r["term"]),
             "start_date": date.fromisoformat(r["start_date"]),
             "end_date": date.fromisoformat(r["end_date"]) if r["end_date"] else None}
        )
    return [
        {
            "source_id": r["id"],
            "full_name": f"{r['first_name']} {tidy_name(r['last_name'])}",
            "birth_date": date.fromisoformat(r["date_of_birth"]) if r["date_of_birth"] else None,
            "photo_url": f"https://www.europarl.europa.eu/mepphoto/{r['id']}.jpg",
            "iso2": iso2.get(r["country_code"]),
            "terms": terms.get(r["id"], []),
        }
        for r in _rows("members")
    ]


def fetch_votes() -> tuple[list[dict], list[dict]]:
    """(events, casts) for main votes only."""
    events = {}
    for r in _rows("votes"):
        if r["is_main"] != "True":
            continue
        events[r["id"]] = {
            "ep_id": r["id"],
            "date": datetime.fromisoformat(r["timestamp"]).date(),
            "question": r["procedure_title"] or None,
            "description": r["display_title"] or r["procedure_title"] or None,
            "result": {"ADOPTED": "Adopted", "REJECTED": "Rejected"}.get(r["result"], r["result"] or None),
            "reference": r["procedure_reference"] or r["reference"] or None,
        }
    casts = [
        {"event_ep_id": r["vote_id"], "member_ep_id": r["member_id"], "option": _POSITION[r["position"]]}
        for r in _rows("member_votes")
        if r["vote_id"] in events and r["position"] in _POSITION
    ]
    return list(events.values()), casts
