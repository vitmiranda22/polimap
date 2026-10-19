"""The Netherlands' House of Representatives (Tweede Kamer): every voted
decision since the March 2021 term, from the House's open data
(gegevensmagazijn.tweedekamer.nl, OData). Most votes are cast per party group
("PVV, 19 members: for"), which formally is the vote of each member of that
group, so a group vote is given to every member seated in it that day; the
rare roll-call (hoofdelijke) votes are per member. Members come with name and
birth date (the House's IDs aren't on Wikidata)."""
import time
from datetime import date

import httpx

BASE = "https://gegevensmagazijn.tweedekamer.nl/OData/v4/2.0/"
FIRST_DAY = date(2021, 3, 31)
TERMS = {"2021": (date(2021, 3, 31), date(2023, 12, 5)), "2023": (date(2023, 12, 6), date(2025, 11, 11)),
         "2025": (date(2025, 11, 12), None)}
_OPTIONS = {"Voor": "yes", "Tegen": "no", "Niet deelgenomen": "absent"}
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; politician data importer)"}


def _pages(path: str, params: dict):
    url, query = BASE + path, params
    while url:
        for attempt in range(6):
            try:
                r = httpx.get(url, params=query, headers=_HEADERS, timeout=180.0)
                if r.status_code == 200:
                    break
            except httpx.TransportError:
                pass
            time.sleep(5 * 2**attempt)
        else:
            raise RuntimeError(f"tweede kamer: {path} unavailable")
        data = r.json()
        yield from data["value"]
        url, query = data.get("@odata.nextLink"), None  # the next link carries the query


def _day(value: str | None) -> date | None:
    return date.fromisoformat(value[:10]) if value else None


def seats() -> list[dict]:
    """[{person, name, birth_date, party, start, end}] for every seat held in a party group."""
    out = []
    for s in _pages("FractieZetelPersoon", {
        "$filter": "Verwijderd eq false",
        "$expand": "Persoon($select=Id,Roepnaam,Tussenvoegsel,Achternaam,Geboortedatum),"
                   "FractieZetel($select=Fractie_Id;$expand=Fractie($select=Afkorting))"}):
        p, zetel = s.get("Persoon"), s.get("FractieZetel") or {}
        if not p or not zetel.get("Fractie"):
            continue
        name = " ".join(x for x in (p.get("Roepnaam"), p.get("Tussenvoegsel"), p.get("Achternaam")) if x)
        out.append({"person": p["Id"], "name": name, "birth_date": _day(p.get("Geboortedatum")),
                    "party": zetel["Fractie"]["Afkorting"], "fraction": zetel["Fractie_Id"],
                    "start": _day(s.get("Van")), "end": _day(s.get("TotEnMet"))})
    return out


def expand(decision: dict, seated: list[dict]) -> list[dict]:
    """One decision's group and member votes -> one cast per member. seated: the
    seats of that day. A member's own (roll-call) vote beats their group's."""
    casts: dict[str, dict] = {}
    by_fraction: dict[str, list[dict]] = {}
    for s in seated:
        by_fraction.setdefault(s["fraction"], []).append(s)
    for v in decision["votes"]:
        if v.get("Vergissing") or v.get("Soort") not in _OPTIONS:
            continue
        if v.get("Persoon_Id"):
            seat = next((s for s in seated if s["person"] == v["Persoon_Id"]), None)
            casts[v["Persoon_Id"]] = {"member_id": v["Persoon_Id"], "option": _OPTIONS[v["Soort"]],
                                      "name": seat["name"] if seat else v.get("ActorNaam"), "party": v.get("ActorFractie"),
                                      "birth_date": seat["birth_date"] if seat else None, "own": True}
            continue
        for s in by_fraction.get(v.get("Fractie_Id"), []):
            if not casts.get(s["person"], {}).get("own"):
                casts[s["person"]] = {"member_id": s["person"], "option": _OPTIONS[v["Soort"]], "name": s["name"],
                                      "party": s["party"], "birth_date": s["birth_date"], "own": False}
    return [{"event_id": decision["id"], **{k: c[k] for k in ("member_id", "option", "name", "party", "birth_date")}}
            for c in casts.values()]


def fetch_all() -> tuple[list[dict], list[dict]]:
    all_seats = seats()
    events, casts = [], []
    for b in _pages("Besluit", {
        "$filter": f"StemmingsSoort ne null and Verwijderd eq false and Agendapunt/Activiteit/Datum ge {FIRST_DAY.isoformat()}T00:00:00Z",
        "$select": "Id,BesluitSoort",
        "$expand": "Stemming($select=Soort,ActorNaam,ActorFractie,Persoon_Id,Fractie_Id,Vergissing),"
                   "Agendapunt($select=Onderwerp;$expand=Activiteit($select=Datum)),Zaak($select=Titel,Onderwerp)"}):
        day = _day(((b.get("Agendapunt") or {}).get("Activiteit") or {}).get("Datum"))
        if not day or not b.get("Stemming"):
            continue
        zaak = (b.get("Zaak") or [{}])[0]
        events.append({"id": b["Id"], "date": day, "question": zaak.get("Onderwerp") or zaak.get("Titel") or b["Agendapunt"].get("Onderwerp"),
                       "description": zaak.get("Titel"), "result": "Passed" if "aangenomen" in (b.get("BesluitSoort") or "") else "Failed"})
        seated = [s for s in all_seats if s["start"] and s["start"] <= day and (s["end"] is None or s["end"] >= day)]
        casts += expand({"id": b["Id"], "votes": b["Stemming"]}, seated)
        if len(events) % 2000 == 0:
            print(f"tweede kamer: {len(events)} decisions")
    return events, casts
