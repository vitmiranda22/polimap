"""Austria's National Council: votes on government and members' bills (and the
motions voted with them) in the XXVI (2017), XXVII (2019) and XXVIII (2024)
legislative periods, from the Parliament's open data (parlament.gv.at: the
filter API lists the bills, each bill's history page gives every vote as
"Dafür: FPÖ, NEOS, dagegen: ÖVP, SPÖ, GRÜNE"). Austria votes by standing up
per party, so a party's vote is given to each of its MPs seated that day, as
for the Dutch House; MPs and their club come from the members list."""
import html
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime

import httpx

SITE = "https://www.parlament.gv.at"
PERIODS = {"XXVI": (date(2017, 11, 9), date(2019, 10, 22)), "XXVII": (date(2019, 10, 23), date(2024, 10, 23)),
           "XXVIII": (date(2024, 10, 24), None)}
BILL_TYPES = ["RV", "IA"]  # Regierungsvorlagen, Initiativanträge
# party names and the one-letter club codes the pages use for them
CODES = {"ÖVP": "V", "SPÖ": "S", "FPÖ": "F", "GRÜNE": "G", "Grüne": "G", "NEOS": "N", "JETZT": "J", "PILZ": "J"}
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; politician data importer)"}


def _get(url: str, **kw) -> httpx.Response | None:
    for attempt in range(5):
        try:
            r = (httpx.post(url, json=kw["body"], headers=_HEADERS, timeout=180.0) if "body" in kw
                 else httpx.get(url, params=kw.get("params"), headers=_HEADERS, timeout=180.0))
            if r.status_code == 200:
                return r
            if r.status_code == 404:
                return None
        except httpx.TransportError:
            pass
        time.sleep(5 * 2**attempt)
    return None


def _day(value: str | None) -> date | None:
    try:
        return datetime.strptime(value.strip()[:10], "%d.%m.%Y").date() if value else None
    except ValueError:
        return None


def parse_vote(text: str) -> dict[str, str] | str | None:
    """A stage's text -> {club code: yes/no}, "unanimous", or None (no recorded vote)."""
    plain = re.sub(r"<[^>]+>", " ", html.unescape(text))
    if "wechselnde" in plain:  # "changing majorities": parts voted differently, no single record
        return None
    m = re.search(r"Dafür:\s*(.*?)(?:[,.]\s*dagegen:\s*(.*?))?(?:\.|$|\))", plain, re.I | re.S)
    if m:
        out = {}
        for side, option in ((m.group(1), "yes"), (m.group(2) or "", "no")):
            for name in re.split(r"[,\s]+", side.strip()):
                code = CODES.get(name) or (name if name in CODES.values() else None)
                if code:
                    out[code] = option
        return out or None
    if re.search(r"\beinstimmig\b", plain) and "wechselnde" not in plain:
        return "unanimous"
    return None


def members() -> list[dict]:
    """[{id, name, seats: [(from, to, club code)]}] for National Council mandates."""
    r = _get(f"{SITE}/Filter/api/filter/data/409?js=eval&showAll=true", body={"NRBR": ["NR"]})
    out = []
    for row in (r.json().get("rows") if r else []) or []:
        attrs = next((x for x in row if isinstance(x, dict)), {})
        seats = [(_day(m.get("mandat_von")), _day(m.get("mandat_bis")), m.get("fraktionscode"))
                 for m in attrs.get("mandate_detail") or [] if m.get("gremium_name") == "Nationalrat" and m.get("mandat_von")]
        if seats and attrs.get("uri"):
            out.append({"id": attrs["uri"].rsplit("/", 1)[-1], "name": attrs.get("zit") or row[0], "seats": seats})
    return out


def expand(event_id: str, day: date, vote: dict | str, mps: list[dict]) -> list[dict]:
    casts = []
    for mp in mps:
        club = next((c for s, e, c in mp["seats"] if s and s <= day and (e is None or day <= e)), None)
        option = "yes" if vote == "unanimous" else vote.get(club) if club else None
        if option:
            casts.append({"event_id": event_id, "member_id": mp["id"], "option": option, "name": mp["name"], "party": club})
    return casts


def _bills(period: str) -> list[tuple[str, str]]:
    r = _get(f"{SITE}/Filter/api/filter/data/101?js=eval&showAll=true", body={"NRBR": ["NR"], "GP_CODE": [period], "VHG": BILL_TYPES})
    rows = (r.json().get("rows") if r else []) or []
    return [(next(x for x in row if isinstance(x, str) and x.startswith("/gegenstand")), row[6]) for row in rows
            if any(isinstance(x, str) and x.startswith("/gegenstand") for x in row)]


def _stages(link: str) -> list[dict]:
    r = _get(SITE + link, params={"json": "true"})
    if not r:
        return []
    found: list[dict] = []

    def walk(o):
        if isinstance(o, dict):
            if "date" in o and "text" in o and isinstance(o["text"], str):
                found.append(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for x in o:
                walk(x)
    walk(r.json())
    return found


def fetch_all() -> tuple[list[dict], list[dict]]:
    mps = members()
    events, casts = [], []
    for period in PERIODS:
        bills = _bills(period)
        with ThreadPoolExecutor(max_workers=6) as pool:
            for (link, title), stages in zip(bills, pool.map(lambda b: _stages(b[0]), bills)):
                for i, st in enumerate(stages):
                    if "Nationalrat" not in st["text"] and "Dafür" not in st["text"]:
                        continue
                    vote, day = parse_vote(st["text"]), _day(st["date"])
                    if not vote or not day:
                        continue
                    eid = f"{link}#{i}"
                    passed = bool(re.search(r"angenommen", st["text"])) and not re.search(r"abgelehnt", st["text"])
                    events.append({"id": eid, "date": day, "question": re.sub(r"<[^>]+>", " ", html.unescape(st["text"]))[:400].strip(),
                                   "description": title, "result": "Passed" if passed else "Failed"})
                    casts += expand(eid, day, vote, mps)
        print(f"nationalrat at: {period}: {len(bills)} bills, {len(events)} votes so far")
    return events, casts
