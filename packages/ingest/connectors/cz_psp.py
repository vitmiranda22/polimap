"""Czechia's Chamber of Deputies: every vote of the 2017, 2021 and 2025 terms
with each deputy's vote, from the Chamber's open data files (psp.cz/sqw/hp.sqw
?k=1300): one zip of votes per term, plus the deputies' register (people,
seats and club memberships with dates). Each vote counts under the club
(party group) the deputy sat in that day; joint election lists (SPOLU) split
back into parties this way."""
import io
import time
import zipfile
from datetime import date, datetime

import httpx

BASE = "https://www.psp.cz/eknih/cdrom/opendata/"
TERMS = {"2017": (date(2017, 10, 21), date(2021, 10, 8)), "2021": (date(2021, 10, 9), date(2025, 10, 4)),
         "2025": (date(2025, 10, 5), None)}
_OPTIONS = {"A": "yes", "B": "no", "N": "no", "C": "abstain", "F": "absent", "@": "absent", "M": "absent"}
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; politician data importer)"}
CLUB = "1"  # organ type: poslanecký klub


def _zip(name: str) -> zipfile.ZipFile:
    for attempt in range(5):
        try:
            r = httpx.get(BASE + name, headers=_HEADERS, timeout=600.0, follow_redirects=True)
            if r.status_code == 200:
                return zipfile.ZipFile(io.BytesIO(r.content))
        except httpx.TransportError:
            pass
        time.sleep(15 * 2**attempt)
    raise RuntimeError(f"psp: {name} unavailable")


def rows(z: zipfile.ZipFile, name: str) -> list[list[str]]:
    """A pipe-separated cp1250 table. The published poslanci.zip carries a wrong checksum for
    poslanec.unl (the data itself reads fine), so the check is skipped."""
    f = z.open(name)
    f._update_crc = lambda data: None  # type: ignore[method-assign]
    return [line.split("|") for line in f.read().decode("cp1250").splitlines() if line]


def _day(value: str) -> date | None:
    value = value.strip()
    for fmt in ("%d.%m.%Y", "%Y-%m-%d %H", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    return None


def register() -> tuple[dict[str, dict], dict[str, list[tuple]]]:
    """({deputy seat id: {person, name, birth_date}}, {person id: [(from, to, club)]})"""
    z = _zip("poslanci.zip")
    people = {r[0]: {"name": f"{r[3].strip()} {r[2].strip()}", "birth_date": _day(r[5])} for r in rows(z, "osoby.unl")}
    seats = {r[0]: {"person": r[1], **people.get(r[1], {"name": None, "birth_date": None})} for r in rows(z, "poslanec.unl")}
    clubs = {r[0]: r[3] for r in rows(z, "organy.unl") if r[2] == CLUB}
    memberships: dict[str, list[tuple]] = {}
    for r in rows(z, "zarazeni.unl"):  # id_osoba | id_of | cl_funkce (0: member of the organ) | od_o | do_o
        if r[1] in clubs and r[2] == "0":
            memberships.setdefault(r[0], []).append((_day(r[3]), _day(r[4]) if r[4].strip() else None, clubs[r[1]]))
    return seats, memberships


def club_on(spans: list[tuple], day: date) -> str | None:
    for start, end, club in spans:
        if start and start <= day and (end is None or day <= end):
            return None if club == "Nezařaz" else club  # non-attached
    return None


def parse_term(votes: list[list[str]], ballots: list[list[str]], seats: dict, memberships: dict) -> tuple[list[dict], list[dict]]:
    events = {}
    for v in votes:  # id | organ | sitting | number | item | date | time | for | against | ... | result (14) | long title (15)
        day = _day(v[5])
        if day:
            events[v[0]] = {"id": v[0], "date": day, "question": (v[15] or v[16]).strip() or f"Vote {v[3]}, sitting {v[2]}",
                            "description": v[15].strip() or None, "result": "Passed" if v[14] == "A" else "Failed"}
    casts = []
    for b in ballots:  # seat id | vote id | result code
        e, seat = events.get(b[1]), seats.get(b[0])
        if e and seat and seat.get("name") and b[2] in _OPTIONS:
            casts.append({"event_id": b[1], "member_id": seat["person"], "option": _OPTIONS[b[2]], "name": seat["name"],
                          "party": club_on(memberships.get(seat["person"], []), e["date"]), "birth_date": seat["birth_date"]})
    return list(events.values()), casts


def fetch_all() -> tuple[list[dict], list[dict]]:
    seats, memberships = register()
    events, casts = [], []
    for term in TERMS:
        z = _zip(f"hl-{term}ps.zip")
        names = z.namelist()
        votes = rows(z, f"hl{term}s.unl")
        ballots = [r for n in names if n.startswith(f"hl{term}h") for r in rows(z, n)]
        e, c = parse_term(votes, ballots, seats, memberships)
        events += e
        casts += c
        print(f"psp: {term}: {len(e)} votes, {len(c)} deputy votes")
    return events, casts
