"""Denmark's Folketing: every recorded vote since the June 2019 election, with
each member's vote, from the Folketing's open data (oda.ft.dk, OData). A
member's party and birth date come from their biography record; the party is
their current (or last) one."""
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import httpx

BASE = "https://oda.ft.dk/api/"
FIRST_DAY = date(2019, 6, 5)
TERMS = {"2019": (date(2019, 6, 5), date(2022, 10, 31)), "2022": (date(2022, 11, 1), None)}
_OPTIONS = {1: "yes", 2: "no", 3: "absent", 4: "abstain"}  # Stemme.typeid: for, imod, fravær, hverken for eller imod
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; politician data importer)"}


def _pages(path: str, params: dict) -> list[dict]:
    out, url, query = [], BASE + path, {**params, "$format": "json"}
    while url:
        for attempt in range(6):
            try:
                r = httpx.get(url, params=query, headers=_HEADERS, timeout=120.0)
                if r.status_code == 200:
                    break
            except httpx.TransportError:
                pass
            time.sleep(5 * 2**attempt)
        else:
            raise RuntimeError(f"folketing: {path} unavailable")
        data = r.json()
        out += data["value"]
        url, query = data.get("odata.nextLink"), None
    return out


def _tag(xml: str, tag: str) -> str | None:
    m = re.search(rf"<{tag}>([^<]*)</{tag}>", xml or "")
    return (m.group(1).strip() or None) if m else None


def member(actor: dict) -> dict:
    """An Aktør record -> {name, party (short name), birth_date}."""
    bio = actor.get("biografi") or ""
    born = _tag(bio, "born")
    try:
        birth = date(int(born[6:10]), int(born[3:5]), int(born[:2])) if born else None
    except ValueError:
        birth = None
    return {"name": actor.get("navn"), "party": _tag(bio, "partyShortname"), "birth_date": birth}


def fetch_all(first_day: date = FIRST_DAY) -> tuple[list[dict], list[dict]]:
    votes = _pages("Afstemning", {"$filter": f"Møde/dato ge datetime'{first_day.isoformat()}'", "$expand": "Møde,Sagstrin/Sag",
                                  "$select": "id,vedtaget,Møde/dato,Sagstrin/Sag/titel,Sagstrin/Sag/titelkort"})
    with ThreadPoolExecutor(max_workers=6) as pool:
        ballots = list(pool.map(lambda v: _pages("Stemme", {"$filter": f"afstemningid eq {v['id']}"}), votes))
        actor_ids = sorted({b["aktørid"] for bs in ballots for b in bs})
        people = dict(zip(actor_ids, pool.map(_actor, actor_ids)))
    events, casts = [], []
    for v, bs in zip(votes, ballots):
        sag = (v.get("Sagstrin") or {}).get("Sag") or {}
        vid = str(v["id"])
        events.append({"id": vid, "date": date.fromisoformat(v["Møde"]["dato"][:10]), "question": sag.get("titelkort") or sag.get("titel"),
                       "description": sag.get("titel"), "result": "Passed" if v.get("vedtaget") else "Failed"})
        casts += [{"event_id": vid, "member_id": str(b["aktørid"]), "option": _OPTIONS[b["typeid"]], **people[b["aktørid"]]}
                  for b in bs if b.get("typeid") in _OPTIONS and people.get(b["aktørid"], {}).get("name")]
    print(f"folketing: {len(events)} votes, {len(people)} members")
    return events, casts


def _actor(actor_id: int) -> dict:
    for attempt in range(6):
        try:
            r = httpx.get(f"{BASE}Aktør({actor_id})", params={"$format": "json"}, headers=_HEADERS, timeout=60.0)
            if r.status_code == 200:
                return member(r.json())
        except (httpx.TransportError, ValueError):
            pass
        time.sleep(5 * 2**attempt)
    return {"name": None, "party": None, "birth_date": None}
