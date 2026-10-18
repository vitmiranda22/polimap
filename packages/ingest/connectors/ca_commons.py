"""Canada's House of Commons recorded divisions since the 38th Parliament
(2004), from ourcommons.ca's public XML. Member IDs are the House's own (not
on Wikidata), so members are matched by name in Canada."""
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import httpx

BASE = "https://www.ourcommons.ca/members/en/votes"
FIRST_PARLIAMENT = 38
_HEADERS = {"User-Agent": "Polimap/0.1 (politician data importer; https://github.com/polimap)"}


def _xml(url: str) -> ET.Element | None:
    for attempt in range(6):
        try:
            r = httpx.get(url, timeout=60.0, follow_redirects=True, headers=_HEADERS)
            if r.status_code == 404:
                return None
            if r.status_code < 500 and r.status_code not in (403, 429):  # 403 = their rate limiter
                r.raise_for_status()
                return ET.fromstring(r.content)
        except httpx.TransportError:
            pass
        time.sleep(15 * 2**attempt)
    raise RuntimeError(f"ourcommons: gave up on {url}")


def _text(el: ET.Element, tag: str) -> str | None:
    found = el.find(tag)
    return found.text if found is not None and found.text else None


def list_votes(parliament: int, session: int) -> list[ET.Element]:
    root = _xml(f"{BASE}/xml?parlSession={parliament}-{session}")
    return list(root.findall("Vote")) if root is not None else []


def fetch_all(last_parliament: int = 45) -> tuple[list[dict], list[dict]]:
    """(events, casts) for every recorded division since the 38th Parliament."""
    votes = [v for p in range(FIRST_PARLIAMENT, last_parliament + 1) for s in (1, 2, 3) for v in list_votes(p, s)]
    events = [{
        "id": f"{_text(v, 'ParliamentNumber')}-{_text(v, 'SessionNumber')}-{_text(v, 'DecisionDivisionNumber')}",
        "date": datetime.fromisoformat(_text(v, "DecisionEventDateTime")).date(),
        "question": _text(v, "DecisionDivisionDocumentTypeName"),
        "description": _text(v, "DecisionDivisionSubject"),
        "result": _text(v, "DecisionResultName"),
    } for v in votes]

    def participants(e: dict) -> list[dict]:
        p, s, n = e["id"].split("-")
        root = _xml(f"{BASE}/{p}/{s}/{n}/xml")
        out = []
        for vp in (root.findall("VoteParticipant") if root is not None else []):
            value = _text(vp, "VoteValueName")
            if value not in ("Yea", "Nay"):  # paired members didn't vote
                continue
            out.append({"event_id": e["id"], "member_id": _text(vp, "PersonId"),
                        "option": "yes" if value == "Yea" else "no",
                        "name": f"{_text(vp, 'PersonOfficialFirstName')} {_text(vp, 'PersonOfficialLastName')}",
                        "party": _text(vp, "CaucusShortName")})
        return out

    with ThreadPoolExecutor(max_workers=3) as pool:  # more trips their rate limiter
        casts = [c for chunk in pool.map(participants, events) for c in chunk]
    return events, casts
