from datetime import date

from packages.api.routers.politicians import _period_start
from packages.ingest.connectors import br_bills, fr_municipales
from packages.ingest.connectors.de_bundestag import _party
from packages.ingest.connectors.es_congreso import _name


def test_es_name_puts_first_name_first() -> None:
    assert _name("Palencia Rubio, Héctor") == "Héctor Palencia Rubio"
    assert _name("Sánchez Pérez-Castejón, Pedro") == "Pedro Sánchez Pérez-Castejón"
    assert _name("Mononym") == "Mononym"


def test_de_party_one_spelling_per_party() -> None:
    assert _party("FDP (Bundestag 2021 - 2025)") == "FDP"
    assert _party("BÜNDNIS 90/­DIE GRÜNEN (Bundestag 2017 - 2021)") == "BÜNDNIS 90/DIE GRÜNEN"
    assert _party("DIE GRÜNEN") == "BÜNDNIS 90/DIE GRÜNEN"
    assert _party("Die Linke.") == "DIE LINKE"
    assert _party(None) is None


def test_fr_municipales_elected_file() -> None:
    nuance = next(iter(fr_municipales.NUANCES))
    rows = [
        ["﻿NOMPSN", "PREPSN", "DATNAIPSN", "CODE_NUANCE_DE_LISTE"],
        ["DUPONT", "Marie", "1970-02-03", nuance],
        ["MARTIN", "Paul", "", "NOT-A-NUANCE"],  # unknown label: skipped
        ["DURAND", "Luc", "", ""],
    ]
    assert fr_municipales.parse(2026, rows) == [
        {"year": 2026, "commune": None, "first_name": "Marie", "last_name": "DUPONT", "birth_date": "1970-02-03", "nuance": nuance}
    ]


def test_br_bills_law_status_and_sponsor(monkeypatch) -> None:
    files = {
        "proposicoes": [
            {"id": "1", "siglaTipo": "PL", "numero": "4148", "ano": "2023", "ementa": "Altera a lei X",
             "dataApresentacao": "2023-08-01T10:00", "ultimoStatus_descricaoSituacao": "Transformado em Norma Jurídica",
             "ultimoStatus_dataHora": "2024-05-02T12:00"},
            {"id": "2", "siglaTipo": "PEC", "numero": "1", "ano": "2023", "ementa": "",
             "dataApresentacao": "2023-02-01", "ultimoStatus_descricaoSituacao": "Arquivada"},
            {"id": "3", "siglaTipo": "REQ", "numero": "9", "ano": "2023"},  # requests aren't bills
        ],
        "proposicoesAutores": [
            {"idProposicao": "1", "idDeputadoAutor": "100", "ordemAssinatura": "1"},
            {"idProposicao": "1", "idDeputadoAutor": "101", "ordemAssinatura": "2"},
            {"idProposicao": "3", "idDeputadoAutor": "102", "ordemAssinatura": "1"},
            {"idProposicao": "2", "idDeputadoAutor": "", "ordemAssinatura": "1"},  # an author who isn't a deputy
        ],
    }
    monkeypatch.setattr(br_bills, "_rows", lambda kind, year: iter(files[kind]))
    bills, authors = br_bills.fetch_year(2023)
    by_id = {b["camara_id"]: b for b in bills}
    assert set(by_id) == {"1", "2"}
    assert by_id["1"]["external_id"] == "PL4148-2023" and by_id["1"]["enacted_date"] == date(2024, 5, 2)
    assert by_id["2"]["enacted_date"] is None and by_id["2"]["title"] == "PEC 1/2023"
    assert authors == [{"camara_id": "1", "deputy_id": "100", "kind": "sponsor"},
                       {"camara_id": "1", "deputy_id": "101", "kind": "cosponsor"}]


def test_period_start_per_chamber() -> None:
    assert _period_start("voteview-dw-nominate-118") == 2023
    assert _period_start("camara-svd-57") == 2023
    assert _period_start("senado-svd-56") == 2019
    assert _period_start("ukparl-svd-2019") == 2019
    assert _period_start("no-number-here") is None
