"""UK House of Commons divisions (recorded votes) since late 2016, from the
Commons Votes API (commonsvotes-api.parliament.uk, public, no key). Member IDs
are the Parliament's own, which Wikidata records as P10428."""
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import httpx

API = "https://commonsvotes-api.parliament.uk/data"
WIKIDATA_PROP = "P10428"


def _get(path: str, params: dict | None = None):
    for attempt in range(6):
        try:
            r = httpx.get(f"{API}/{path}", params=params, timeout=60.0)
            if r.status_code in (400, 404):  # a few withdrawn divisions have no detail
                return None
            if r.status_code not in (429, 500, 502, 503, 504):
                r.raise_for_status()
                return r.json()
        except httpx.TransportError:
            pass
        time.sleep(5 * 2**attempt)
    raise RuntimeError(f"commons votes: gave up on {path}")


def division_ids() -> list[int]:
    ids, skip = [], 0
    while True:
        page = _get("divisions.json/search", {"queryParameters.skip": skip, "queryParameters.take": 25})
        if not page:
            return ids
        ids += [d["DivisionId"] for d in page]
        skip += len(page)


def fetch_divisions(ids: list[int]) -> tuple[list[dict], list[dict]]:
    """(events, casts) for the given divisions; tellers count as votes on their side."""
    with ThreadPoolExecutor(max_workers=8) as pool:
        details = list(pool.map(lambda i: _get(f"division/{i}.json"), ids))
    events, casts = [], []
    for d in details:
        if not d:
            continue
        events.append({
            "uk_id": str(d["DivisionId"]),
            "date": datetime.fromisoformat(d["Date"]).date(),
            "question": d.get("Title"),
            "description": d.get("FriendlyTitle") or d.get("Title"),
            "result": "Passed" if d["AyeCount"] > d["NoCount"] else "Failed",
        })
        for side, option in (("Ayes", "yes"), ("AyeTellers", "yes"), ("Noes", "no"), ("NoTellers", "no")):
            for m in d.get(side) or []:
                casts.append({"event_uk_id": str(d["DivisionId"]), "member_id": str(m["MemberId"]), "option": option,
                              "name": m["Name"], "party": m.get("Party")})
    return events, casts


MEMBERS_API = "https://members-api.parliament.uk/api/Members/Search"


def fetch_members() -> list[dict]:
    """Every MP and peer in the Members API (past and present): [{member_id, name, party}]."""
    out, skip = [], 0
    while True:
        for attempt in range(6):
            try:
                r = httpx.get(MEMBERS_API, params={"skip": skip, "take": 20}, timeout=60.0)
                if r.status_code == 200:
                    break
            except httpx.TransportError:
                pass
            time.sleep(5 * 2**attempt)
        else:
            raise RuntimeError(f"members api: gave up at skip={skip}")
        items = r.json()["items"]
        if not items:
            return out
        for m in items:
            v = m["value"]
            out.append({"member_id": str(v["id"]), "name": v["nameDisplayAs"], "party": (v.get("latestParty") or {}).get("name")})
        skip += len(items)
