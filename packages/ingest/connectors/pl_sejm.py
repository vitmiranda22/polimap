"""Poland's Sejm: every electronic vote of the 9th (2019-23) and 10th (2023-)
terms with each MP's vote, from the Sejm's API (api.sejm.gov.pl). MP numbers
restart each term, so members are keyed by term and matched by name and
birth date."""
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import httpx

BASE = "https://api.sejm.gov.pl/sejm/"
TERMS = {"9": (date(2019, 11, 12), date(2023, 11, 12)), "10": (date(2023, 11, 13), None)}
_OPTIONS = {"YES": "yes", "NO": "no", "ABSTAIN": "abstain", "ABSENT": "absent"}
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; politician data importer)"}


def _get(path: str):
    for attempt in range(6):
        try:
            r = httpx.get(BASE + path, headers=_HEADERS, timeout=120.0)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 404:
                return None
        except (httpx.TransportError, ValueError):
            pass
        time.sleep(5 * 2**attempt)
    return None


def parse_voting(term: str, v: dict, mps: dict[int, dict]) -> tuple[dict, list[dict]] | None:
    """One vote -> (event, casts); None for votes on lists of candidates (electing officers)."""
    if v.get("kind") != "ELECTRONIC":
        return None
    vid = f"{term}-{v['sitting']}-{v['votingNumber']}"
    event = {"id": vid, "date": date.fromisoformat(v["date"][:10]), "question": v.get("topic") or v.get("title"),
             "description": v.get("title"), "result": "Passed" if (v.get("yes") or 0) > (v.get("no") or 0) else "Failed"}
    casts = []
    for m in v.get("votes", []):
        if m.get("vote") not in _OPTIONS:
            continue
        mp = mps.get(m["MP"], {})
        casts.append({"event_id": vid, "member_id": f"{term}-{m['MP']}", "option": _OPTIONS[m["vote"]],
                      "name": f"{m.get('firstName', '')} {m.get('lastName', '')}".strip(), "party": m.get("club") if m.get("club") != "niez." else None,  # niez.: independent
                      "birth_date": date.fromisoformat(mp["birthDate"]) if mp.get("birthDate") else None})
    return event, casts


def fetch_all(terms: list[str] | None = None) -> tuple[list[dict], list[dict]]:
    events, casts = [], []
    for term in terms or list(TERMS):
        mps = {m["id"]: m for m in _get(f"term{term}/MP") or []}
        sittings = sorted({d["proceeding"] for d in _get(f"term{term}/votings") or []})
        with ThreadPoolExecutor(max_workers=8) as pool:
            # each sitting lists its votes (without the members'); then one request per vote for those
            paths = [f"term{term}/votings/{s}/{v['votingNumber']}"
                     for s, votes in zip(sittings, pool.map(lambda s: _get(f"term{term}/votings/{s}") or [], sittings))
                     for v in votes if v.get("kind") == "ELECTRONIC"]
            for v in pool.map(_get, paths):
                got = parse_voting(term, v, mps) if v else None
                if got:
                    events.append(got[0])
                    casts += got[1]
        print(f"sejm: term {term}: {len(paths)} votes ({len(casts)} member votes so far)")
    return events, casts

