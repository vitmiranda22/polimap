"""Sweden's Riksdag: every recorded vote since the 2010/11 session, from the
Riksdag's bulk files (data.riksdagen.se/dataset/votering), one zip per session
with one JSON file per vote listing every member's vote. Members carry the
Riksdag's own ID (intressent_id), which Wikidata stores as P1214.

The site drops connections from unknown clients now and then, so requests
identify as a browser and retry."""
import io
import json
import time
import zipfile
from datetime import date

import httpx

URL = "https://data.riksdagen.se/dataset/votering/votering-{start}{end:02d}.json.zip"
FIRST_SESSION = 2010
WIKIDATA_PROP = "P1214"
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; politician data importer)"}
_OPTIONS = {"Ja": "yes", "Nej": "no", "Avstår": "abstain", "Frånvarande": "absent"}
# a term (mandatperiod) runs from the autumn after an election to the next one
TERMS = {"2010": (date(2010, 10, 4), date(2014, 9, 28)), "2014": (date(2014, 9, 29), date(2018, 9, 23)),
         "2018": (date(2018, 9, 24), date(2022, 9, 25)), "2022": (date(2022, 9, 26), None)}


def _zip(start: int) -> zipfile.ZipFile | None:
    for attempt in range(6):
        try:
            r = httpx.get(URL.format(start=start, end=(start + 1) % 100), headers=_HEADERS, timeout=300.0, follow_redirects=True)
            if r.status_code == 404:
                return None
            if r.status_code == 200:
                return zipfile.ZipFile(io.BytesIO(r.content))
        except httpx.TransportError:
            pass
        time.sleep(10 * 2**attempt)
    raise RuntimeError(f"riksdag: session {start}/{start + 1} unavailable")


def titles(session: str) -> dict[str, str]:
    """{report code ('AU10'): title} for a session ('2023/24'): the vote files carry only the code."""
    out: dict[str, str] = {}
    url, params = "https://data.riksdagen.se/dokumentlista/", {"doktyp": "bet", "rm": session, "utformat": "json", "sz": "200"}
    while url:
        for attempt in range(6):
            try:
                r = httpx.get(url, params=params, headers=_HEADERS, timeout=120.0, follow_redirects=True)
                if r.status_code == 200:
                    break
            except httpx.TransportError:
                pass
            time.sleep(10 * 2**attempt)
        else:
            return out  # titles are a nicety: the votes stand without them
        page = r.json()["dokumentlista"]
        for d in page.get("dokument") or []:
            if d.get("beteckning") and d.get("titel"):
                out[d["beteckning"]] = d["titel"]
        url, params = page.get("@nasta_sida"), None
    return out


def parse_vote(data: dict, report_titles: dict[str, str] | None = None) -> tuple[dict, list[dict]] | None:
    """One vote file -> (event, casts); None for votes on the reasoning
    (motivering) rather than the decision itself."""
    rows = (data.get("dokvotering") or {}).get("votering") or []  # a few files hold null
    rows = [rows] if isinstance(rows, dict) else rows
    rows = [r for r in rows if r.get("avser") == "sakfrågan"]
    if not rows:
        return None
    first = rows[0]
    day = next((r["datum"] for r in rows if r.get("datum")), None)  # missing on some rows or whole files
    if not day:
        return None
    yes = sum(r.get("rost") == "Ja" for r in rows)
    no = sum(r.get("rost") == "Nej" for r in rows)
    event = {"id": first["votering_id"], "date": date.fromisoformat(day[:10]),
             "question": f"{first['beteckning']} point {first['punkt']} ({first['rm']})",
             "description": (report_titles or {}).get(first["beteckning"]), "result": "Passed" if yes > no else "Failed"}
    casts = [{"event_id": first["votering_id"], "member_id": r["intressent_id"], "option": _OPTIONS[r["rost"]],
              "name": f"{r.get('fornamn', '')} {r.get('efternamn', '')}".strip() or r.get("namn"), "party": r.get("parti") if r.get("parti") not in (None, "", "-") else None}  # "-": independent
             for r in rows if r.get("rost") in _OPTIONS and r.get("intressent_id")]
    return event, casts


def fetch_all() -> tuple[list[dict], list[dict]]:
    """(events, casts) for every session from FIRST_SESSION to the current one."""
    events, casts = [], []
    for start in range(FIRST_SESSION, date.today().year + 1):
        z = _zip(start)
        if z is None:
            continue
        n = 0
        report_titles = titles(f"{start}/{(start + 1) % 100:02d}")
        for name in z.namelist():
            got = parse_vote(json.loads(z.read(name).decode("utf-8-sig")), report_titles)
            if got:
                events.append(got[0])
                casts += got[1]
                n += 1
        print(f"riksdag: {start}/{start + 1}: {n} votes")
    return events, casts
