"""German Bundestag named votes (namentliche Abstimmungen), from the
abgeordnetenwatch.de API (CC0, no key). Members are keyed by the site's
politician ID, which Wikidata records as P5355."""
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import httpx

API = "https://www.abgeordnetenwatch.de/api/v2"
WIKIDATA_PROP = "P5355"
# legislature period id -> (start, end)
PERIODS = {
    67: (date(2005, 9, 18), date(2009, 10, 27)), 83: (date(2009, 10, 27), date(2013, 10, 22)),
    97: (date(2013, 10, 22), date(2017, 10, 24)), 111: (date(2017, 10, 24), date(2021, 10, 25)),
    132: (date(2021, 10, 26), date(2025, 3, 24)), 161: (date(2025, 3, 25), None),
}
_OPTIONS = {"yes": "yes", "no": "no", "abstain": "abstain", "no_show": "absent"}
_HEADERS = {"User-Agent": "Polimap/0.1 (politician data importer; https://github.com/polimap)"}


def _get(path: str, params: dict) -> dict:
    # the API sometimes answers with an HTML error page; retry those too
    for attempt in range(8):
        try:
            r = httpx.get(f"{API}/{path}", params=params, headers=_HEADERS, timeout=60.0)
            if r.status_code == 200:
                return r.json()
        except (httpx.TransportError, ValueError):
            pass
        time.sleep(5 * 2**attempt)
    raise RuntimeError(f"abgeordnetenwatch: gave up on {path} {params}")


def _all(path: str, params: dict) -> list[dict]:
    out, start = [], 0
    while True:
        page = _get(path, {**params, "range_start": start, "range_end": 1000})
        out += page["data"]
        start += len(page["data"])
        if not page["data"] or start >= page["meta"]["result"]["total"]:
            return out


def _party(fraction_label: str | None) -> str | None:
    """'FDP (Bundestag 2021 - 2025)' -> 'FDP'; one spelling per party
    ('BÜNDNIS 90/­DIE GRÜNEN', 'DIE GRÜNEN' -> 'BÜNDNIS 90/DIE GRÜNEN'; 'Die Linke.' -> 'DIE LINKE')."""
    if not fraction_label:
        return None
    name = re.sub(r"\s*\(.*\)$", "", fraction_label).replace("­", "").strip().rstrip(".")
    if "GRÜNE" in name.upper():
        return "BÜNDNIS 90/DIE GRÜNEN"
    if name.upper() == "DIE LINKE":
        return "DIE LINKE"
    return name


def fetch_all() -> tuple[list[dict], list[dict]]:
    """(events, casts) for every named vote in the periods above."""
    events, casts = [], []
    for period in PERIODS:
        politician = {m["id"]: m["politician"] for m in _all("candidacies-mandates", {"parliament_period": period})}
        polls = _all("polls", {"field_legislature": period})
        for p in polls:
            events.append({"id": str(p["id"]), "date": date.fromisoformat(p["field_poll_date"]),
                           "question": p["label"], "description": p["label"], "result": None})
        def poll_votes(p: dict) -> tuple[int, list[dict]]:
            try:
                return p["id"], _all("votes", {"poll": p["id"]})
            except RuntimeError as e:  # one stubborn poll shouldn't sink the period
                print(f"bundestag: poll {p['id']} skipped: {e}")
                return p["id"], []

        with ThreadPoolExecutor(max_workers=2) as pool:  # the API struggles with more
            per_poll = list(pool.map(poll_votes, polls))
        for poll_id, votes in per_poll:
            for v in votes:
                pol = politician.get(v["mandate"]["id"])
                if not pol or v.get("vote") not in _OPTIONS:
                    continue
                casts.append({"event_id": str(poll_id), "member_id": str(pol["id"]), "option": _OPTIONS[v["vote"]],
                              "name": pol["label"], "party": _party((v.get("fraction") or {}).get("label"))})
        print(f"bundestag: period {period}: {len(polls)} polls")
    return events, casts
