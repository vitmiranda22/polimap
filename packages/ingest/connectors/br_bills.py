"""Bills in Brazil's Chamber of Deputies (ordinary bills, complementary laws and
constitutional amendments: PL, PLP, PEC) with their authors, one year at a time,
from the Chamber's open-data files (dadosabertos.camara.leg.br). A bill that
"became a legal norm" is a law; the first signer is the sponsor."""
import csv
import io
import tempfile
import time
from datetime import date

import httpx

URL = "https://dadosabertos.camara.leg.br/arquivos/{kind}/csv/{kind}-{year}.csv"
FIRST_YEAR = 2003
TYPES = {"PL", "PLP", "PEC"}


def _rows(kind: str, year: int):
    for attempt in range(5):
        try:
            with tempfile.TemporaryFile() as tmp:
                with httpx.stream("GET", URL.format(kind=kind, year=year), timeout=900.0, follow_redirects=True) as r:
                    if r.status_code == 404:
                        return
                    r.raise_for_status()
                    for chunk in r.iter_bytes():
                        tmp.write(chunk)
                tmp.seek(0)
                yield from csv.DictReader(io.TextIOWrapper(tmp, encoding="utf-8-sig"), delimiter=";")
            return
        except httpx.TransportError:
            if attempt == 4:
                raise
            time.sleep(30)


def fetch_year(year: int) -> tuple[list[dict], list[dict]]:
    """(bills, authors) presented in `year`."""
    bills = {}
    for r in _rows("proposicoes", year):
        if r.get("siglaTipo") not in TYPES:
            continue
        status = r.get("ultimoStatus_descricaoSituacao") or ""
        enacted = "Norma Jur" in status  # "Transformado em Norma Jurídica"
        bills[r["id"]] = {
            "camara_id": r["id"],
            "external_id": f"{r['siglaTipo']}{r['numero']}-{r['ano']}",
            "title": (r.get("ementa") or f"{r['siglaTipo']} {r['numero']}/{r['ano']}").strip(),
            "summary": (r.get("ementaDetalhada") or None),
            "introduced_date": date.fromisoformat(r["dataApresentacao"][:10]) if r.get("dataApresentacao") else None,
            "enacted_date": date.fromisoformat(r["ultimoStatus_dataHora"][:10]) if enacted and r.get("ultimoStatus_dataHora") else None,
            "status": status or None,
            "url": r.get("urlInteiroTeor") or None,
        }
    authors = [
        {"camara_id": a["idProposicao"], "deputy_id": a["idDeputadoAutor"],
         "kind": "sponsor" if a.get("ordemAssinatura") == "1" else "cosponsor"}
        for a in _rows("proposicoesAutores", year)
        if a.get("idProposicao") in bills and a.get("idDeputadoAutor")
    ]
    return list(bills.values()), authors
