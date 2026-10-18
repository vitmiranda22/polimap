from datetime import date

from packages.ingest.connectors.br_camara import legislature_dates, parse_year, tidy_name
from packages.ingest.repository import _match_by_name, _name_key


def test_tidy_name() -> None:
    assert tidy_name("ABELARDO ANDRÉA") == "Abelardo Andréa"
    assert tidy_name("JOSÉ DA SILVA E SOUZA") == "José da Silva e Souza"
    assert tidy_name("Tabata Amaral") == "Tabata Amaral"  # mixed case untouched


def test_match_by_name_rules() -> None:
    d1, d2 = date(1950, 1, 1), date(1960, 1, 1)
    assert _match_by_name([("a", d1), ("b", d2)], d2) == "b"  # birth date decides between namesakes
    assert _match_by_name([("a", None)], d1) == "a"  # unique name, one date missing
    assert _match_by_name([("a", d1)], None) == "a"
    assert _match_by_name([("a", None), ("b", None)], None) is None  # common name: never guess
    assert _match_by_name([("a", d1)], d2) is None  # different birth dates: different people
    assert _match_by_name([("a", date(1912, 12, 7))], date(1912, 7, 12)) == "a"  # day/month swapped
    assert _match_by_name([("a", date(1912, 1, 1))], date(1912, 7, 12)) == "a"  # year-only date
    assert _match_by_name([("a", None)], d1, allow_missing_date=False) is None  # US: a name alone isn't enough


def _rc(id_: str, orgao: str) -> dict[str, str]:
    return {"id": id_, "siglaOrgao": orgao, "data": "2025-02-04", "descricao": "Aprovado o requerimento",
            "ultimaApresentacaoProposicao_descricao": "PL 1234/2025 - Isenção do IR", "aprovacao": "1"}


def _vote(event: str, deputy: str, voto: str) -> dict[str, str]:
    return {"idVotacao": event, "deputado_id": deputy, "voto": voto, "deputado_siglaPartido": "PT",
            "deputado_siglaUf": "SP", "deputado_idLegislatura": "57"}


def test_parse_year_keeps_plenary_and_maps_votes() -> None:
    events, casts = parse_year(
        [_rc("1-1", "PLEN"), _rc("2-1", "CCJC")],
        [_vote("1-1", "10", "Sim"), _vote("1-1", "11", "Não"), _vote("1-1", "12", "Obstrução"),
         _vote("1-1", "13", "Artigo 17"), _vote("2-1", "10", "Sim")],
    )
    assert [e["camara_id"] for e in events] == ["1-1"]  # committee vote dropped
    assert events[0]["description"] == "PL 1234/2025 - Isenção do IR"
    assert events[0]["result"] == "Approved"
    assert [c["option"] for c in casts] == ["yes", "no", "obstruction", "absent"]
    assert casts[0]["party"] == "PT" and casts[0]["legislature"] == 57


def test_legislature_dates() -> None:
    assert legislature_dates(57) == (date(2023, 2, 1), None)  # current: open-ended
    assert legislature_dates(52) == (date(2003, 2, 1), date(2007, 1, 31))


def test_name_key_ignores_case_and_accents() -> None:
    assert _name_key("José Antônio da Silva") == _name_key("JOSE ANTONIO DA SILVA")
