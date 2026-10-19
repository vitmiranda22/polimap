"""Mexico's Chamber of Deputies: every recorded vote of the 65th (2021-24) and
66th (2024-27) legislatures, read from the Chamber's parliamentary
information system (sitl.diputados.gob.mx). There is no data file: each
deputy has a page per session period listing the day's votes in order, with
their vote; a vote is identified by its day and its number in that day's
list. The party comes from the logo on the deputy's profile page."""
import re
import ssl
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from html import unescape

import httpx

LEGISLATURES = {  # name: (site, votes page, first day, last day)
    "LXV": ("https://sitl.diputados.gob.mx/LXV_leg/", "votaciones_por_pernplxv.php", date(2021, 9, 1), date(2024, 8, 31)),
    "LXVI": ("https://sitl.diputados.gob.mx/LXVI_leg/", "votaciones_por_pernplxvi.php", date(2024, 9, 1), None),
}
MAX_DEPUTY_ID = 620  # seat holders and substitutes
MAX_PERIOD = 10
_OPTIONS = {"A favor": "yes", "En contra": "no", "Abstención": "abstain", "Ausente": "absent"}
_PARTIES = {"morena", "pan", "pri", "pt", "pvem", "mc", "prd", "pes"}  # logo file names
_MONTHS = {m: i for i, m in enumerate(["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
                                       "septiembre", "octubre", "noviembre", "diciembre"], 1)}
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; politician data importer)"}
# the site omits its intermediate certificate; Windows' own store has it (the bundled list doesn't)
# shortcut: on a non-Windows host, add RapidSSL TLS RSA CA G1 to this context
_TLS = ssl.create_default_context()
_CELL = re.compile(r"<t[dr][^>]*>(.*?)</t[dr]>", re.I | re.S)


def _get(url: str, **params) -> str:
    for attempt in range(5):
        try:
            r = httpx.get(url, params=params, headers=_HEADERS, timeout=90.0, follow_redirects=True, verify=_TLS)
            if r.status_code == 200:
                return r.content.decode("utf-8", errors="replace")
            if r.status_code == 404:
                return ""
        except httpx.TransportError:
            pass
        time.sleep(5 * 2**attempt)
    return ""


def _text(html: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def _day(text: str) -> date | None:
    m = re.fullmatch(r"(\d{1,2}) (\w+),? (\d{4})", text.strip())
    return date(int(m.group(3)), _MONTHS[m.group(2).lower()], int(m.group(1))) if m and m.group(2).lower() in _MONTHS else None


def parse_votes(html: str) -> tuple[str | None, list[tuple[date, int, str, str]]]:
    """A deputy's period page -> (their name, [(day, number in the day, title, vote)])."""
    name = re.search(r'curricula\.php\?dipt=\d+"[^>]*>\s*([^<|]+)', html)  # the link to their profile
    out, day = [], None
    cells = [_text(c) for c in _CELL.findall(html)]
    i = 0
    while i < len(cells):
        if (d := _day(cells[i])) is not None:
            day = d
        elif day and cells[i].isdigit() and i + 2 < len(cells) and cells[i + 2] in _OPTIONS:
            out.append((day, int(cells[i]), cells[i + 1], cells[i + 2]))
            i += 2
        i += 1
    return (name.group(1).strip() if name else None), out


def parse_party(html: str) -> str | None:
    """The parliamentary group from the profile's logo ('images/pri.webp', 'images/LogoMorena.jpg')."""
    found = (p.upper() for p in re.findall(r'src="images/(?:logo)?([a-z]+)\.(?:png|webp|jpe?g)"', html, re.I) if p.lower() in _PARTIES)
    return next(found, None)


def _deputy(site: str, page: str, dipt: int) -> tuple[str, str | None, list] | None:
    votes, name = [], None
    for pert in range(1, MAX_PERIOD + 1):
        got_name, got = parse_votes(_get(site + page, iddipt=dipt, pert=pert))
        name = name or got_name
        votes += got
    if not name or not votes:
        return None
    return name, parse_party(_get(site + "curricula.php", dipt=dipt)), votes


def fetch_all() -> tuple[list[dict], list[dict]]:
    events: dict[str, dict] = {}
    casts = []
    for leg, (site, page, _, _) in LEGISLATURES.items():
        with ThreadPoolExecutor(max_workers=6) as pool:
            deputies = list(pool.map(lambda d: _deputy(site, page, d), range(1, MAX_DEPUTY_ID + 1)))
        for dipt, got in enumerate(deputies, 1):
            if not got:
                continue
            name, party, votes = got
            for day, n, title, vote in votes:
                eid = f"{leg}-{day.isoformat()}-{n}"
                events.setdefault(eid, {"id": eid, "date": day, "question": title, "description": None, "result": None})
                # the same person keeps one ID across legislatures only by name; dipt numbers restart
                casts.append({"event_id": eid, "member_id": f"{leg}-{dipt}", "option": _OPTIONS[vote], "name": name.title(), "party": party})
        print(f"diputados mx: {leg}: {sum(1 for d in deputies if d)} deputies, {len(events)} votes so far")
    tally: dict[str, int] = {}
    for c in casts:  # the pages give no result: passed when more said yes than no
        tally[c["event_id"]] = tally.get(c["event_id"], 0) + {"yes": 1, "no": -1}.get(c["option"], 0)
    for e in events.values():
        e["result"] = "Passed" if tally.get(e["id"], 0) > 0 else "Failed"
    return list(events.values()), casts
