"""Brazil's Chamber of Deputies (Câmara dos Deputados) from its public bulk files:
every deputy, and every plenary roll call and individual vote since 2003.
No API key. https://dadosabertos.camara.leg.br/swagger/api.html#staticfile
"""
import csv
import io
from datetime import date

import httpx

BULK = "https://dadosabertos.camara.leg.br/arquivos"
FIRST_YEAR = 2003  # bulk vote files start here
CURRENT_LEGISLATURE = 57  # 2023-2027

_VOTE = {
    "Sim": "yes",
    "Não": "no",
    "Abstenção": "abstain",
    "Obstrução": "obstruction",  # deliberately not voting to deny quorum
    "Artigo 17": "absent",  # the presiding officer, who doesn't vote
}


def _csv(path: str) -> list[dict[str, str]]:
    response = httpx.get(f"{BULK}/{path}", timeout=300.0)
    response.raise_for_status()
    return list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig")), delimiter=";"))


_PARTICLES = {"de", "da", "do", "das", "dos", "e", "di", "del", "van", "von"}


def tidy_name(name: str) -> str:
    """Older Chamber records are ALL CAPS: "JOSÉ DA SILVA" -> "José da Silva"
    (Portuguese particles stay lowercase). Mixed-case names are left alone."""
    if not name.isupper():
        return name
    words = name.lower().split()
    return " ".join(w if i and w in _PARTICLES else w.capitalize() for i, w in enumerate(words))


def _date(value: str) -> date | None:
    try:
        return date.fromisoformat(value[:10]) if value else None
    except ValueError:
        return None


def legislature_dates(n: int) -> tuple[date, date | None]:
    """Legislatures run Feb 1 to Jan 31, four years; the 57th began in 2023.
    The current one gets no end date (the term is open)."""
    start = 2023 - 4 * (CURRENT_LEGISLATURE - n)
    return date(start, 2, 1), None if n == CURRENT_LEGISLATURE else date(start + 4, 1, 31)


def fetch_deputies() -> list[dict]:
    """Every deputy in the Chamber's records (all legislatures)."""
    deputies = []
    for row in _csv("deputados/csv/deputados.csv"):
        camara_id = row["uri"].rsplit("/", 1)[-1]
        deputies.append(
            {
                "source_id": camara_id,
                "full_name": tidy_name(row["nome"]),
                "alt_names": [tidy_name(row["nomeCivil"])] if row["nomeCivil"] else [],
                "birth_date": _date(row["dataNascimento"]),
                "photo_url": f"https://www.camara.leg.br/internet/deputado/bandep/{camara_id}.jpg",
                "first_legislature": int(row["idLegislaturaInicial"] or 0) or None,
                "last_legislature": int(row["idLegislaturaFinal"] or 0) or None,
            }
        )
    return deputies


def parse_year(roll_calls: list[dict[str, str]], votes: list[dict[str, str]]) -> tuple[list[dict], list[dict]]:
    """Plenary roll calls and their individual votes for one year's files.
    Committee votes are skipped: they're most of the file, and the plenary
    is where bills pass or fail."""
    events = {}
    for r in roll_calls:
        if r["siglaOrgao"] != "PLEN":
            continue
        events[r["id"]] = {
            "camara_id": r["id"],
            "date": _date(r["data"]),
            "question": r["descricao"] or None,
            "description": r["ultimaApresentacaoProposicao_descricao"] or r["descricao"] or None,
            "result": {"1": "Approved", "0": "Rejected"}.get(r["aprovacao"]),
        }
    casts = [
        {
            "event_camara_id": v["idVotacao"],
            "deputy_camara_id": v["deputado_id"],
            "option": _VOTE.get(v["voto"], "absent"),
            "party": v["deputado_siglaPartido"] or None,
            "state": v["deputado_siglaUf"] or None,
            "legislature": int(v["deputado_idLegislatura"]) if v["deputado_idLegislatura"] else None,
        }
        for v in votes
        if v["idVotacao"] in events
    ]
    return list(events.values()), casts


def fetch_year(year: int) -> tuple[list[dict], list[dict]]:
    return parse_year(
        _csv(f"votacoes/csv/votacoes-{year}.csv"), _csv(f"votacoesVotos/csv/votacoesVotos-{year}.csv")
    )
