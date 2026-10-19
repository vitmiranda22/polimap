"""Switzerland's National Council: every electronic vote of the 51st (2019-23)
and 52nd (2023-) legislative periods, with each councillor's vote, from the
Parliament's web services (ws.parlament.ch, OData). The ballots table is too
big to filter by period, so votes are listed first and their ballots fetched
one vote at a time. Councillors carry the Parliament's person number, which
Wikidata stores as P1307."""
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

import httpx

BASE = "https://ws.parlament.ch/odata.svc/"
WIKIDATA_PROP = "P1307"
PERIODS = {"51": (date(2019, 12, 2), date(2023, 12, 3)), "52": (date(2023, 12, 4), None)}
_OPTIONS = {1: "yes", 2: "no", 3: "abstain", 5: "absent", 6: "absent"}  # Ja, Nein, Enthaltung, hat nicht teilgenommen, entschuldigt
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; politician data importer)"}


def _rows(entity: str, flt: str, page: int = 1000) -> list[dict]:
    out, skip = [], 0
    while True:
        for attempt in range(6):
            try:
                r = httpx.get(BASE + entity, params={"$filter": flt, "$top": str(page), "$skip": str(skip), "$format": "json"},
                              headers=_HEADERS, timeout=180.0)
                if r.status_code == 200:
                    break
            except httpx.TransportError:
                pass
            time.sleep(5 * 2**attempt)
        else:
            raise RuntimeError(f"parlament.ch: {entity} unavailable")
        d = r.json()["d"]
        rows = d if isinstance(d, list) else d.get("results", [])
        out += rows
        if len(rows) < page:
            return out
        skip += page


def ms_date(value: str | None) -> date | None:
    m = re.search(r"\((-?\d+)", value or "")
    return (datetime(1970, 1, 1) + timedelta(milliseconds=int(m.group(1)), hours=1)).date() if m else None


def parse_vote(vote: dict, ballots: list[dict]) -> tuple[dict, list[dict]]:
    vid = str(vote["ID"])
    yes = sum(b.get("Decision") == 1 for b in ballots)
    no = sum(b.get("Decision") == 2 for b in ballots)
    subject = " — ".join(x for x in (vote.get("Subject"), vote.get("MeaningYes")) if x)
    event = {"id": vid, "date": ms_date(vote.get("VoteEnd")), "question": subject or vote.get("BusinessTitle"),
             "description": vote.get("BusinessTitle"), "result": "Passed" if yes > no else "Failed"}
    casts = [{"event_id": vid, "member_id": str(b["PersonNumber"]), "option": _OPTIONS[b["Decision"]],
              "name": f"{b.get('FirstName', '')} {b.get('LastName', '')}".strip(), "party": b.get("ParlGroupCode") or None}
             for b in ballots if b.get("Decision") in _OPTIONS and b.get("PersonNumber")]
    return event, casts


def fetch_all(periods: list[str] | None = None) -> tuple[list[dict], list[dict]]:
    events, casts = [], []
    for period in periods or list(PERIODS):
        votes = _rows("Vote", f"Language eq 'DE' and IdLegislativePeriod eq {period}")
        with ThreadPoolExecutor(max_workers=6) as pool:
            for v, ballots in zip(votes, pool.map(lambda v: _rows("Voting", f"Language eq 'DE' and IdVote eq {v['ID']}"), votes)):
                if ballots and ms_date(v.get("VoteEnd")):
                    event, c = parse_vote(v, ballots)
                    events.append(event)
                    casts += c
        print(f"nationalrat: period {period}: {len(votes)} votes ({len(casts)} councillor votes so far)")
    return events, casts
