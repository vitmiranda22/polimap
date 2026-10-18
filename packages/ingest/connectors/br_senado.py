"""Brazil's Federal Senate roll-call votes since 2003, from the Senate's open
data API (legis.senado.leg.br/dadosabertos, no key). Secret ballots have no
individual votes and are skipped. Senators are matched by name in Brazil."""
import time
from datetime import date

import httpx

API = "https://legis.senado.leg.br/dadosabertos/plenario/lista/votacao"
FIRST_YEAR = 2003
_OPTIONS = {"Sim": "yes", "Não": "no", "Abstenção": "abstain"}


def _as_list(x) -> list:
    return x if isinstance(x, list) else [x] if x else []


def _month(year: int, month: int) -> list[dict]:
    end = date(year + (month == 12), month % 12 + 1, 1)
    url = f"{API}/{year}{month:02d}01/{end.year}{end.month:02d}01"
    for attempt in range(8):
        try:
            r = httpx.get(url, headers={"Accept": "application/json"}, timeout=120.0)
            if r.status_code == 200:
                return _as_list((r.json()["ListaVotacoes"].get("Votacoes") or {}).get("Votacao"))
        except (httpx.TransportError, ValueError):
            pass
        time.sleep(5 * 2**attempt)
    raise RuntimeError(f"senado: gave up on {url}")


def fetch_all() -> tuple[list[dict], list[dict]]:
    events, casts, seen = [], [], set()
    today = date.today()
    for year in range(FIRST_YEAR, today.year + 1):
        for month in range(1, 13 if year < today.year else today.month + 1):
            try:
                month_votes = _month(year, month)
            except RuntimeError as e:  # a stubborn month is skipped (logged), not fatal
                print(f"senado: {year}-{month:02d} skipped: {e}")
                continue
            for v in month_votes:
                vid = f"{v['CodigoSessao']}-{v.get('CodigoSessaoVotacao') or v.get('SequencialSessao')}"
                if v.get("Secreta") == "S" or vid in seen:  # month ranges share their boundary day
                    continue
                seen.add(vid)
                events.append({"id": vid, "date": date.fromisoformat(v["DataSessao"]),
                               "question": v.get("DescricaoIdentificacaoMateria"),
                               "description": v.get("DescricaoVotacao"),
                               "result": {"A": "Approved", "R": "Rejected"}.get(v.get("Resultado"))})
                for p in _as_list((v.get("Votos") or {}).get("VotoParlamentar")):
                    if p.get("Voto") in _OPTIONS:
                        casts.append({"event_id": vid, "member_id": p["CodigoParlamentar"], "option": _OPTIONS[p["Voto"]],
                                      "name": p["NomeParlamentar"], "party": p.get("SiglaPartido"), "photo_url": p.get("Foto")})
        print(f"senado: {year}: {len(events)} roll calls so far")
    return events, casts
