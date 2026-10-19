"""Argentina's Chamber of Deputies: recorded (nominal) votes from 2011 to 2018,
the span the Chamber publishes as open data (datos.hcdn.gob.ar: one file of
votes, one of each deputy's vote and bloc). Deputies are listed as
'SURNAME Given names' with no ID, so they're matched by name."""
import csv
import io
import time
from datetime import date

import httpx

_DATASET = "https://datos.hcdn.gob.ar:443/dataset/2e08ab84-09f4-4aac-86b3-9573ca9810db/resource/"
VOTES_URL = _DATASET + "28bdc184-d8e3-4d50-b5b5-e2151f902ac7/download/actas-datos-generales-2.4.csv"
DETAIL_URL = _DATASET + "262cc543-3186-401b-b35e-dcdb2635976d/download/detalle-actas-datos-generales-2.4.csv"
# half the chamber is renewed every two years on 10 December
PERIODS = {"2009": (date(2009, 12, 10), date(2011, 12, 9)), "2011": (date(2011, 12, 10), date(2013, 12, 9)),
           "2013": (date(2013, 12, 10), date(2015, 12, 9)), "2015": (date(2015, 12, 10), date(2017, 12, 9)),
           "2017": (date(2017, 12, 10), date(2019, 12, 9))}
_OPTIONS = {"AFIRMATIVO": "yes", "NEGATIVO": "no", "ABSTENCION": "abstain", "AUSENTE": "absent"}
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; politician data importer)"}


def _csv(url: str) -> list[dict]:
    for attempt in range(5):
        try:
            r = httpx.get(url, headers=_HEADERS, timeout=600.0, follow_redirects=True)
            if r.status_code == 200:
                return list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))))
        except httpx.TransportError:
            pass
        time.sleep(15 * 2**attempt)
    raise RuntimeError(f"hcdn: {url} unavailable")


def name(listed: str) -> str:
    """'ABDALA DE MATARAZZO Norma Amanda' -> 'Norma Amanda Abdala De Matarazzo' (surname words are the upper-case ones)"""
    words = listed.split()
    surname = [w for w in words if w.isupper() and (len(w) > 1 or w == "Y")]
    given = [w for w in words if w not in surname]
    return " ".join(given + [w.title() for w in surname]) if given and surname else listed.title()


def parse(votes: list[dict], details: list[dict]) -> tuple[list[dict], list[dict]]:
    events = [{"id": v["acta_id"], "date": date.fromisoformat(v["fecha"]), "question": v["titulo"].strip(), "description": None,
               "result": "Passed" if v["resultado"].strip().upper() == "AFIRMATIVO" else "Failed"} for v in votes if v.get("fecha")]
    known = {e["id"] for e in events}
    casts = [{"event_id": d["acta_id"], "member_id": name(d["diputado_nombre"]), "option": _OPTIONS[d["voto"].strip()],
              "name": name(d["diputado_nombre"]), "party": d["bloque"].strip() or None}
             for d in details if d["acta_id"] in known and d["voto"].strip() in _OPTIONS and d["diputado_nombre"].strip()]
    return events, casts


def fetch_all() -> tuple[list[dict], list[dict]]:
    return parse(_csv(VOTES_URL), _csv(DETAIL_URL))
