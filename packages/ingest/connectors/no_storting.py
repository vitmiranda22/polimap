"""Norway's Storting: every vote on every case since the 2021 election, with
each representative's vote, from the Storting's open data
(data.stortinget.no): cases per session, votes per case, results per vote.
Representatives carry the Storting's own ID, which Wikidata stores as P3072."""
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

import httpx

BASE = "https://data.stortinget.no/eksport/"
WIKIDATA_PROP = "P3072"
FIRST_SESSION = 2021
TERMS = {"2021": (date(2021, 10, 1), date(2025, 9, 30)), "2025": (date(2025, 10, 1), None)}
_OPTIONS = {2: "yes", 3: "no", 1: "absent"}  # checked against a vote's totals: 2 for, 3 against, 1 not present
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; politician data importer)"}


def _get(path: str, **params) -> dict:
    for attempt in range(6):
        try:
            r = httpx.get(BASE + path, params={**params, "format": "json"}, headers=_HEADERS, timeout=120.0)
            if r.status_code == 200:
                return r.json()
        except (httpx.TransportError, ValueError):
            pass
        time.sleep(5 * 2**attempt)
    return {}


def ms_date(value: str | None) -> date | None:
    """'/Date(1770117245403+0100)/' -> 2026-02-03 (in Norway's time zone, close enough for a day)"""
    m = re.search(r"\((-?\d+)", value or "")
    # epoch + offset, not fromtimestamp: Windows rejects dates before 1970 (most birth dates)
    return (datetime(1970, 1, 1) + timedelta(milliseconds=int(m.group(1)), hours=1)).date() if m else None


def parse_results(vote: dict, title: str | None, results: list[dict]) -> tuple[dict, list[dict]]:
    vid = str(vote["votering_id"])
    event = {"id": vid, "date": ms_date(vote["votering_tid"]), "question": vote.get("votering_tema") or title,
             "description": title, "result": "Passed" if vote.get("vedtatt") else "Failed"}
    casts = []
    for r in results:
        rep = r.get("representant") or {}
        if r.get("votering") in _OPTIONS and rep.get("id"):
            casts.append({"event_id": vid, "member_id": rep["id"], "option": _OPTIONS[r["votering"]],
                          "name": f"{rep.get('fornavn', '')} {rep.get('etternavn', '')}".strip(),
                          "party": (rep.get("parti") or {}).get("id"), "birth_date": ms_date(rep.get("foedselsdato"))})
    return event, casts


def fetch_all(first_session: int = FIRST_SESSION) -> tuple[list[dict], list[dict]]:
    events, casts = [], []
    for start in range(first_session, date.today().year + 1):
        cases = _get("saker", sesjonid=f"{start}-{start + 1}").get("saker_liste") or []
        with ThreadPoolExecutor(max_workers=6) as pool:
            votes = [(v, c.get("korttittel") or c.get("tittel"))
                     for c, vs in zip(cases, pool.map(lambda c: _get("voteringer", sakid=c["id"]).get("sak_votering_liste") or [], cases))
                     for v in vs]
            results = pool.map(lambda v: _get("voteringsresultat", voteringid=v[0]["votering_id"]).get("voteringsresultat_liste") or [], votes)
            for (v, title), res in zip(votes, results):
                if res and ms_date(v.get("votering_tid")):
                    event, c = parse_results(v, title, res)
                    events.append(event)
                    casts += c
        print(f"storting: {start}-{start + 1}: {len(cases)} cases, {len(events)} votes so far")
    return events, casts
