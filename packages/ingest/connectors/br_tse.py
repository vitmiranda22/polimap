"""Every candidate in every Brazilian election since 1994 (councillor to
president), from the Superior Electoral Court's open data (dadosabertos.tse.jus.br):
civil and ballot names, birth date and party. Every Brazilian candidate must run
for a party, so this gives a party to local politicians no other source covers."""
import csv
import io
import tempfile
import time
import zipfile
from datetime import date, datetime

import httpx

URL = "https://cdn.tse.jus.br/estatistica/sead/odsele/consulta_cand/consulta_cand_{year}.zip"
YEARS = range(1994, date.today().year + 1, 2)


def _date(value: str) -> date | None:
    try:
        return datetime.strptime(value, "%d/%m/%Y").date()
    except ValueError:
        return None


def candidates(year: int):
    """Yields {name, ballot_name, birth_date, party, office, elected} for one election year."""
    with tempfile.TemporaryFile() as tmp:
        for attempt in range(5):  # the CDN sometimes drops big downloads midway; start over
            tmp.seek(0)
            tmp.truncate()
            try:
                with httpx.stream("GET", URL.format(year=year), timeout=900.0, follow_redirects=True) as r:
                    if r.status_code == 404:
                        return
                    r.raise_for_status()
                    for chunk in r.iter_bytes():
                        tmp.write(chunk)
                break
            except httpx.TransportError:
                if attempt == 4:
                    raise
                time.sleep(30)
        tmp.seek(0)
        with zipfile.ZipFile(tmp) as z:
            names = [n for n in z.namelist() if n.lower().endswith(".csv")]
            if any("brasil" in n.lower() for n in names):  # national file repeats every state's rows
                names = [n for n in names if "brasil" in n.lower()]
            for name in names:
                with z.open(name) as f:
                    for row in csv.DictReader(io.TextIOWrapper(f, encoding="latin1"), delimiter=";"):
                        yield {
                            "name": row.get("NM_CANDIDATO", ""), "ballot_name": row.get("NM_URNA_CANDIDATO", ""),
                            "birth_date": _date(row.get("DT_NASCIMENTO", "")), "party": row.get("SG_PARTIDO", ""),
                            "office": row.get("DS_CARGO", ""), "elected": "ELEITO" in row.get("DS_SIT_TOT_TURNO", "")
                                                                            and "NÃO" not in row.get("DS_SIT_TOT_TURNO", ""),
                        }
