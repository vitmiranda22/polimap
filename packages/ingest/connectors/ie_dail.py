"""Ireland's Dáil: every division since the 32nd Dáil (2016), with each TD's
vote, from the Oireachtas API (api.oireachtas.ie). Divisions list members by
their Oireachtas code; parties come from the members list, with dates."""
import time
from datetime import date

import httpx

BASE = "https://api.oireachtas.ie/v1/"
DAILS = {"32": (date(2016, 3, 10), date(2020, 1, 14)), "33": (date(2020, 2, 20), date(2024, 11, 8)),
         "34": (date(2024, 11, 29), None)}
_TALLIES = {"taVotes": "yes", "nilVotes": "no", "staonVotes": "abstain"}
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; politician data importer)"}


def _get(path: str, **params) -> dict:
    for attempt in range(6):
        try:
            r = httpx.get(BASE + path, params=params, headers=_HEADERS, timeout=120.0)
            if r.status_code == 200:
                return r.json()
        except (httpx.TransportError, ValueError):
            pass
        time.sleep(5 * 2**attempt)
    raise RuntimeError(f"oireachtas: {path} unavailable")


def _day(value: str | None) -> date | None:
    return date.fromisoformat(value[:10]) if value else None


def members() -> dict[str, dict]:
    """{member code: {name, parties: [(start, end, party)]}} for every TD of the Dáils above."""
    out: dict[str, dict] = {}
    for house in DAILS:
        for r in _get("members", chamber="dail", house_no=house, limit=500)["results"]:
            m = r["member"]
            entry = out.setdefault(m["memberCode"], {"name": m["fullName"], "parties": []})
            for ms in m.get("memberships", []):
                for p in ms["membership"].get("parties", []):
                    rng = p["party"]["dateRange"]
                    entry["parties"].append((_day(rng.get("start")), _day(rng.get("end")), p["party"]["showAs"]))
    return out


def party_on(parties: list[tuple], day: date) -> str | None:
    for start, end, name in parties:
        if start and start <= day and (end is None or day <= end):
            return None if name == "Independent" else name
    return None


def parse_division(div: dict, people: dict[str, dict]) -> tuple[dict, list[dict]]:
    day = date.fromisoformat(div["date"])
    vid = div["uri"].split("/division/")[-1]
    event = {"id": vid, "date": day, "question": (div.get("subject") or {}).get("showAs"),
             "description": (div.get("debate") or {}).get("showAs"),
             "result": "Passed" if div.get("outcome") == "Carried" else "Failed"}
    casts = []
    for tally, option in _TALLIES.items():
        for m in ((div.get("tallies") or {}).get(tally) or {}).get("members", []):
            code = m["member"]["memberCode"]
            p = people.get(code)
            casts.append({"event_id": vid, "member_id": code, "option": option,
                          "name": p["name"] if p else m["member"]["showAs"],
                          "party": party_on(p["parties"], day) if p else None})
    return event, casts


def fetch_all() -> tuple[list[dict], list[dict]]:
    people = members()
    events, casts, skip = [], [], 0
    first = min(start for start, _ in DAILS.values())
    while True:
        page = _get("divisions", chamber="dail", date_start=first.isoformat(), limit=500, skip=skip)["results"]
        for r in page:
            event, c = parse_division(r["division"], people)
            events.append(event)
            casts += c
        if len(page) < 500:
            break
        skip += 500
    print(f"oireachtas: {len(events)} divisions, {len(people)} TDs")
    return events, casts
