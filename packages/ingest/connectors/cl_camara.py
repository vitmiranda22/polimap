"""Chile's Chamber of Deputies: every vote on a bill (Proyecto de Ley) since the
March 2018 term, with each deputy's vote, from the Chamber's open-data web
services (opendata.camara.cl). Deputies come with birth date and dated party
memberships, so each vote counts under the party they belonged to that day.
Their IDs aren't on Wikidata; names carry both surnames."""
import re
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import httpx

BASE = "https://opendata.camara.cl/camaradiputados/WServices/"
NS = {"c": "http://opendata.camara.cl/camaradiputados/v1"}
FIRST_YEAR = 2018
TERMS = {"2018": (date(2018, 3, 11), date(2022, 3, 10)), "2022": (date(2022, 3, 11), date(2026, 3, 10)),
         "2026": (date(2026, 3, 11), None)}
_OPTIONS = {"Afirmativo": "yes", "En Contra": "no", "Abstencion": "abstain", "Abstención": "abstain"}
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; politician data importer)"}


def _xml(path: str, **params) -> ET.Element | None:
    for attempt in range(6):
        try:
            r = httpx.get(BASE + path, params=params, headers=_HEADERS, timeout=180.0)
            if r.status_code == 200:
                return ET.fromstring(r.content)
        except (httpx.TransportError, ET.ParseError):
            pass
        time.sleep(5 * 2**attempt)
    return None


def _t(el: ET.Element | None, path: str) -> str | None:
    found = el.find(path, NS) if el is not None else None
    return found.text.strip() if found is not None and found.text else None


def _day(value: str | None) -> date | None:
    return date.fromisoformat(value[:10]) if value else None


def bill_titles(first_year: int = 2000) -> dict[str, str]:
    """{bulletin number ('17286-05'): bill name}, from the yearly lists of members' bills (mociones)
    and government bills (mensajes): votes name only the bulletin."""
    out = {}
    for year in range(first_year, date.today().year + 1):
        for kind in ("retornarMocionesXAnno", "retornarMensajesXAnno"):
            root = _xml(f"WSLegislativo.asmx/{kind}", prmAnno=str(year))
            for p in root.iter(f"{{{NS['c']}}}ProyectoLey") if root is not None else []:
                if (number := _t(p, "c:NumeroBoletin")) and (name := _t(p, "c:Nombre")):
                    out[number] = name
    return out


def bulletin(description: str | None) -> str | None:
    """'Boletín N° 17286-05' -> '17286-05'"""
    m = re.search(r"(\d+-\d+)", description or "")
    return m.group(1) if m else None


def deputies() -> dict[str, dict]:
    """{deputy id: {name, birth_date, parties: [(start, end, alias)]}}"""
    root = _xml("WSDiputado.asmx/retornarDiputados")
    out = {}
    for d in root.iterfind("c:Diputado", NS) if root is not None else []:
        name = " ".join(x for x in (_t(d, "c:Nombre"), _t(d, "c:ApellidoPaterno"), _t(d, "c:ApellidoMaterno")) if x)
        parties = [(_day(_t(m, "c:FechaInicio")), _day(_t(m, "c:FechaTermino")), _t(m, "c:Partido/c:Alias"))
                   for m in d.iterfind("c:Militancias/c:Militancia", NS)]
        out[_t(d, "c:Id")] = {"name": name, "birth_date": _day(_t(d, "c:FechaNacimiento")), "parties": parties}
    return out


def party_on(parties: list[tuple], day: date) -> str | None:
    """The party a deputy belonged to on `day` (independents: None)."""
    for start, end, alias in parties:
        if start and start <= day and (end is None or day <= end):
            return None if alias in (None, "IND") else alias
    return None


def parse_vote(root: ET.Element, people: dict[str, dict]) -> tuple[dict, list[dict]]:
    vid = _t(root, "c:Id")
    day = _day(_t(root, "c:Fecha"))
    event = {"id": vid, "date": day, "question": _t(root, "c:Descripcion"), "description": None,
             "result": "Passed" if _t(root, "c:Resultado") == "Aprobado" else "Failed"}
    casts = []
    for v in root.iterfind("c:Votos/c:Voto", NS):
        did, option = _t(v, "c:Diputado/c:Id"), _t(v, "c:OpcionVoto")
        if not did or option not in _OPTIONS:
            continue
        p = people.get(did)
        name = p["name"] if p else " ".join(x for x in (_t(v, "c:Diputado/c:Nombre"), _t(v, "c:Diputado/c:ApellidoPaterno"),
                                                       _t(v, "c:Diputado/c:ApellidoMaterno")) if x)
        casts.append({"event_id": vid, "member_id": did, "option": _OPTIONS[option], "name": name,
                      "party": party_on(p["parties"], day) if p and day else None, "birth_date": p["birth_date"] if p else None})
    return event, casts


def fetch_all(first_year: int = FIRST_YEAR) -> tuple[list[dict], list[dict]]:
    people = deputies()
    events, casts = [], []
    for year in range(first_year, date.today().year + 1):
        listing = _xml("WSLegislativo.asmx/retornarVotacionesXAnno", prmAnno=str(year))
        ids = [_t(v, "c:Id") for v in listing.iterfind("c:Votacion", NS)
               if _t(v, "c:Tipo") == "Proyecto de Ley"] if listing is not None else []
        with ThreadPoolExecutor(max_workers=6) as pool:
            for root in pool.map(lambda i: _xml("WSLegislativo.asmx/retornarVotacionDetalle", prmVotacionId=i), ids):
                if root is not None and _t(root, "c:Fecha"):
                    event, c = parse_vote(root, people)
                    events.append(event)
                    casts += c
        print(f"camara cl: {year}: {len(ids)} bill votes ({len(casts)} votes so far)")
    return events, casts

