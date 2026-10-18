"""Spain's Congreso de los Diputados recorded votes for the 14th and 15th
legislatures (December 2019 onward), from congreso.es open data: each voting
day's page lists one JSON file per vote, with every deputy's vote. Deputies
come as "Surname, Firstname" with no ID, so they're matched by name in Spain."""
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import httpx

BASE = "https://www.congreso.es"
_PAGE = BASE + "/es/opendata/votaciones?p_p_id=votaciones&p_p_lifecycle=0&p_p_state=normal&p_p_mode=view"
LEGISLATURES = {"XIV": (date(2019, 12, 3), date(2023, 5, 29)), "XV": (date(2023, 8, 17), None)}
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; Polimap/0.1; politician data importer)"}
_OPTIONS = {"Sí": "yes", "No": "no", "Abstención": "abstain", "No vota": "absent"}


def _get(url: str) -> httpx.Response | None:
    for attempt in range(6):
        try:
            r = httpx.get(url, headers=_HEADERS, timeout=60.0, follow_redirects=True)
            if r.status_code == 200:
                return r
            if r.status_code == 404:
                return None
        except httpx.TransportError:
            pass
        time.sleep(5 * 2**attempt)
    return None


def voting_days(legislature: str) -> list[date]:
    """Every day with votes in a legislature (the page's own calendar list)."""
    r = _get(f"{_PAGE}&targetLegislatura={legislature}")
    m = re.search(r"diasVotaciones\s*=\s*\[([^\]]*)\]", r.text) if r else None
    return sorted(date(int(d[:4]), int(d[4:6]), int(d[6:])) for d in re.findall(r"\d{8}", m.group(1))) if m else []


def _vote_files(legislature: str, day: date) -> list[str]:
    r = _get(f"{_PAGE}&targetLegislatura={legislature}&targetDate={day:%d/%m/%Y}")
    return sorted(set(re.findall(r"webpublica/opendata/votaciones/[^\"']+?\.json", r.text))) if r else []


def _name(listed: str) -> str:
    """'Palencia Rubio, Héctor' -> 'Héctor Palencia Rubio'"""
    surname, _, first = listed.partition(",")
    return f"{first.strip()} {surname.strip()}".strip()


def fetch_all() -> tuple[list[dict], list[dict]]:
    """(events, casts) for every recorded vote in the legislatures above."""
    files = []
    for leg in LEGISLATURES:
        days = voting_days(leg)
        with ThreadPoolExecutor(max_workers=4) as pool:
            for chunk in pool.map(lambda d: _vote_files(leg, d), days):
                files += chunk
        print(f"congreso: {leg}: {len(days)} voting days, {len(files)} votes so far")

    def one(path: str) -> tuple[dict, list[dict]] | None:
        r = _get(f"{BASE}/{path}")
        if not r:
            return None
        try:
            data = r.json()
        except ValueError:
            return None
        info = data.get("informacion", {})
        d, m, y = (int(x) for x in info.get("fecha", "1/1/1900").split("/"))
        vid = path.rsplit("/", 1)[-1].removesuffix(".json")
        event = {"id": vid, "date": date(y, m, d), "question": info.get("titulo"),
                 "description": info.get("textoExpediente") or info.get("titulo"),
                 "result": "Passed" if (totals := data.get("totales", {})).get("afavor", 0) > totals.get("enContra", 0) else "Failed"}
        casts = [{"event_id": vid, "member_id": _name(v["diputado"]), "option": _OPTIONS[v["voto"]],
                  "name": _name(v["diputado"]), "party": v.get("grupo")}
                 for v in data.get("votaciones", []) if v.get("voto") in _OPTIONS and v.get("diputado")]
        return event, casts

    events, casts = [], []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for got in pool.map(one, files):
            if got:
                events.append(got[0])
                casts += got[1]
    return events, casts
