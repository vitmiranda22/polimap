"""Australia's House of Representatives: every division since the 45th
Parliament (2016), with each member's vote, from They Vote For You
(theyvoteforyou.org.au, OpenAustralia Foundation). Needs a free API key
(sign up on the site, then THEYVOTEFORYOU_API_KEY in .env).

The divisions list returns at most 100 per request, so it's read in monthly
windows; each division's page lists the members' votes.
shortcut: written from the API documentation without a key to test against;
check the first run's numbers."""
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import httpx

BASE = "https://theyvoteforyou.org.au/api/v1/"
FIRST_DAY = date(2016, 8, 30)
PARLIAMENTS = {"2016": (date(2016, 8, 30), date(2019, 4, 11)), "2019": (date(2019, 7, 2), date(2022, 4, 11)),
               "2022": (date(2022, 7, 26), date(2025, 3, 28)), "2025": (date(2025, 7, 22), None)}
_OPTIONS = {"aye": "yes", "no": "no"}


def _get(path: str, key: str, **params) -> list | dict:
    for attempt in range(6):
        try:
            r = httpx.get(BASE + path, params={**params, "key": key}, timeout=120.0)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (401, 403):
                raise RuntimeError("They Vote For You refused the API key")
        except httpx.TransportError:
            pass
        time.sleep(5 * 2**attempt)
    raise RuntimeError(f"theyvoteforyou: {path} unavailable")


def parse_division(d: dict) -> tuple[dict, list[dict]]:
    did = str(d["id"])
    event = {"id": did, "date": date.fromisoformat(d["date"]), "question": d.get("name"), "description": d.get("summary"),
             "result": "Passed" if (d.get("aye_votes") or 0) > (d.get("no_votes") or 0) else "Failed"}
    casts = []
    for v in d.get("votes", []):
        m = v.get("member") or {}
        person = (m.get("person") or {}).get("id")
        if v.get("vote") in _OPTIONS and person:
            casts.append({"event_id": did, "member_id": str(person), "option": _OPTIONS[v["vote"]],
                          "name": f"{m.get('first_name', '')} {m.get('last_name', '')}".strip(), "party": m.get("party")})
    return event, casts


def fetch_all(key: str) -> tuple[list[dict], list[dict]]:
    ids: set[int] = set()
    start = FIRST_DAY
    while start <= date.today():
        end = start + timedelta(days=30)
        for d in _get("divisions.json", key, house="representatives", start_date=start.isoformat(), end_date=end.isoformat()):
            ids.add(d["id"])
        start = end + timedelta(days=1)
    events, casts = [], []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for d in pool.map(lambda i: _get(f"divisions/{i}.json", key), sorted(ids)):
            event, c = parse_division(d)
            events.append(event)
            casts += c
    print(f"theyvoteforyou: {len(events)} divisions")
    return events, casts
