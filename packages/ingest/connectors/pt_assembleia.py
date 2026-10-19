"""Portugal's Assembly of the Republic: plenary votes on initiatives in the XV
(2022), XVI (2024) and XVII (2025) legislatures, from the Assembly's open data
files (parlamento.pt, Dados Abertos: Iniciativas and Informação Base, one JSON
file per legislature). Votes are recorded per party ("A Favor: PSD, CH ..."),
so a party's vote is given to each of its deputies seated that day, as for
the Dutch House. Unanimous votes count as yes for every deputy seated."""
import html
import re
import time
from datetime import date

import httpx

SITE = "https://www.parlamento.pt"
# legislature: (number in the folder list, newest first; start; end)
LEGISLATURES = {"XVII": (0, date(2025, 6, 3), None), "XVI": (1, date(2024, 3, 26), date(2025, 6, 2)),
                "XV": (2, date(2022, 3, 29), date(2024, 3, 25))}
_SECTIONS = {"A Favor": "yes", "Contra": "no", "Abstenção": "abstain", "Ausência": "absent"}
_SEATED = ("Efetivo", "Efetivo Temporário", "Efetivo Definitivo")
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; politician data importer)"}


def _get(url: str) -> httpx.Response:
    for attempt in range(5):
        try:
            r = httpx.get(url, headers=_HEADERS, timeout=600.0, follow_redirects=True)
            if r.status_code == 200:
                return r
        except httpx.TransportError:
            pass
        time.sleep(15 * 2**attempt)
    raise RuntimeError(f"parlamento.pt: {url} unavailable")


def _file(listing: str, index: int) -> list | dict:
    """The JSON file in the index-th legislature folder of a Dados Abertos listing page."""
    folders = re.findall(r'href="(/Cidadania/Paginas/\w+\.aspx\?t=[0-9a-f]+&amp;Path=[^"]+)"', _get(SITE + listing).text)
    links = re.findall(r'href="([^"]*doc\.txt[^"]*json[^"]*)"', _get(SITE + html.unescape(folders[index])).text)
    return _get(html.unescape(links[0])).json()


def _day(value: str | None) -> date | None:
    return date.fromisoformat(value[:10]) if value else None


def parse_detail(detail: str | None) -> dict[str, str]:
    """'A Favor: <I>PSD</I>, <I> CH</I><BR>Contra:<I>PCP</I>' -> {'PSD': 'yes', 'CH': 'yes', 'PCP': 'no'}
    (named individual deputies, '2-Ana Silva (PS)', are left out)."""
    out = {}
    for section in re.split(r"<BR>", detail or "", flags=re.I):
        label, _, rest = section.partition(":")
        option = _SECTIONS.get(label.strip())
        if option:
            for party in re.findall(r"<I>\s*([^<]+?)\s*</I>", rest):
                if not re.match(r"\d+-", party):
                    out[party] = option
    return out


def deputies(info: dict) -> list[dict]:
    """[{id, name, seats: [(from, to)], groups: [(from, to, party)]}]"""
    return [{"id": str(int(d["DepCadId"])), "name": d.get("DepNomeParlamentar") or d.get("DepNomeCompleto"),
             "seats": [(_day(s.get("sioDtInicio")), _day(s.get("sioDtFim"))) for s in d.get("DepSituacao") or [] if s.get("sioDes") in _SEATED],
             "groups": [(_day(g.get("gpDtInicio")), _day(g.get("gpDtFim")), g.get("gpSigla")) for g in d.get("DepGP") or []]}
            for d in info.get("Deputados") or [] if d.get("DepCadId")]


def _within(spans, day: date) -> bool:
    return any(s and s <= day and (e is None or day <= e) for s, e, *_ in spans)


def expand(vote: dict, deps: list[dict]) -> list[dict]:
    day = _day(vote["data"])
    parties = parse_detail(vote.get("detalhe"))
    casts = []
    for d in deps:
        if not _within(d["seats"], day):
            continue
        party = next((p for s, e, p in d["groups"] if s and s <= day and (e is None or day <= e)), None)
        option = parties.get(party) if parties else ("yes" if str(vote.get("unanime")).lower() in ("true", "unanime", "1") else None)
        if option and party:
            casts.append({"event_id": vote["id"], "member_id": d["id"], "option": option, "name": d["name"], "party": party})
    return casts


def fetch_all() -> tuple[list[dict], list[dict]]:
    events, casts, seen = [], [], set()
    for leg, (index, _, _) in LEGISLATURES.items():
        deps = deputies(_file("/Cidadania/Paginas/DAInformacaoBase.aspx", index))
        for ini in _file("/Cidadania/Paginas/DAIniciativas.aspx", index):
            for ev in ini.get("IniEventos") or []:
                for v in ev.get("Votacao") or []:
                    if v.get("tipoReuniao") != "RP" or not v.get("data") or v["id"] in seen:  # plenary votes only
                        continue
                    seen.add(v["id"])
                    events.append({"id": v["id"], "date": _day(v["data"]), "question": v.get("descricao") or ini.get("IniTitulo"),
                                   "description": ini.get("IniTitulo"), "result": "Passed" if v.get("resultado") == "Aprovado" else "Failed"})
                    casts += expand(v, deps)
        print(f"assembleia: {leg}: {len(events)} votes so far, {len(deps)} deputies")
    return events, casts
