"""Finland's Eduskunta: every plenary vote since the 2019 parliament, with each
MP's vote, from the Eduskunta's open data API (avoindata.eduskunta.fi). Each
vote is listed in Finnish and Swedish; the Finnish row is used. Members carry
the Eduskunta's person number and party group abbreviation."""
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import httpx

BASE = "https://avoindata.eduskunta.fi/api/v1/tables/"
FIRST_YEAR = 2019
TERMS = {"2019": (date(2019, 4, 24), date(2023, 4, 3)), "2023": (date(2023, 4, 12), None)}
_OPTIONS = {"Jaa": "yes", "Ei": "no", "Tyhjää": "abstain", "Poissa": "absent"}
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; politician data importer)"}


def _rows(table: str, column: str, value: str) -> list[dict]:
    """Every row of `table` where `column` equals `value` (100 per page)."""
    out, page = [], 0
    while True:
        for attempt in range(6):
            try:
                r = httpx.get(BASE + table + "/rows", params={"perPage": 100, "page": page, "columnName": column, "columnValue": value},
                              headers=_HEADERS, timeout=120.0)
                if r.status_code == 200:
                    break
            except httpx.TransportError:
                pass
            time.sleep(5 * 2**attempt)
        else:
            raise RuntimeError(f"eduskunta: {table} unavailable")
        data = r.json()
        out += [dict(zip(data["columnNames"], row)) for row in data["rowData"]]
        if not data.get("hasMore"):
            return out
        page += 1


def parse_vote(v: dict, members: list[dict]) -> tuple[dict, list[dict]]:
    vid = v["AanestysId"]
    yes, no = int((v.get("AanestysTulosJaa") or "0").strip() or 0), int((v.get("AanestysTulosEi") or "0").strip() or 0)
    event = {"id": vid, "date": date.fromisoformat(v["IstuntoPvm"][:10]),
             "question": v.get("AanestysOtsikko") or v.get("KohtaOtsikko"), "description": v.get("KohtaOtsikko"),
             "result": "Passed" if yes > no else "Failed"}
    casts = [{"event_id": vid, "member_id": m["EdustajaHenkiloNumero"].strip(), "option": _OPTIONS[m["EdustajaAanestys"].strip()],
              "name": f"{m['EdustajaEtunimi'].strip()} {m['EdustajaSukunimi'].strip()}",
              "party": (m.get("EdustajaRyhmaLyhenne") or "").strip() or None}
             for m in members if (m.get("EdustajaAanestys") or "").strip() in _OPTIONS and (m.get("EdustajaHenkiloNumero") or "").strip()]
    return event, casts


def fetch_all(first_year: int = FIRST_YEAR) -> tuple[list[dict], list[dict]]:
    events, casts = [], []
    for year in range(first_year, date.today().year + 1):
        votes = [v for v in _rows("SaliDBAanestys", "IstuntoVPVuosi", str(year))
                 if v["KieliId"] == "1" and v.get("AanestysMitatoity") != "1"]  # Finnish rows, not annulled
        with ThreadPoolExecutor(max_workers=6) as pool:
            for v, members in zip(votes, pool.map(lambda v: _rows("SaliDBAanestysEdustaja", "AanestysId", v["AanestysId"]), votes)):
                event, c = parse_vote(v, members)
                events.append(event)
                casts += c
        print(f"eduskunta: {year}: {len(votes)} votes ({len(casts)} member votes so far)")
    return events, casts
