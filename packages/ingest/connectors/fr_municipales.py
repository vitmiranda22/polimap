"""Political labels (nuances) of French municipal candidates, from the
Ministry of the Interior on data.gouv.fr: list leaders in 2014 and 2020 (first
round results, communes of 1,000+ inhabitants; no birth dates), and every
councillor elected in the 2026 first round (with birth dates). Every list
carries a nuance (PS, LR, "various right"...); the 2026 results file blanks
candidate names, hence the elected-candidates file for that year."""
import csv
import io

import httpx

FILES = {
    2014: ("https://www.data.gouv.fr/storage/f/2014-03-25T16-06-23/muni-2014-resultats-com-1000-et-plus-t1.txt", "latin1", ";"),
    2020: ("https://static.data.gouv.fr/resources/elections-municipales-2020-resultats/20200525-133704/"
           "2020-05-18-resultats-communes-de-1000-et-plus.txt", "latin1", "\t"),
    2026: ("https://static.data.gouv.fr/resources/elections-municipales-2026-resultats-du-premier-tour/20260320-164100/"
           "municipales-2026-candidats-elus-france-entiere-tour-1-2026-03-20.csv", "utf-8", ";"),
}

# nuance -> ("party", Wikidata QID) to use that party's position, or (left/right, authority);
# unclassified labels (LDIV divers, LNC non classé, LREG regionalist, LGJ yellow vests) are left out
NUANCES: dict[str, tuple] = {
    "LEXG": (-0.95, None), "LCOM": ("party", "Q192821"), "LFG": ("party", "Q29348702"), "LPG": ("party", "Q922707"),
    "LFI": ("party", "Q27978402"), "LSOC": ("party", "Q170972"), "LRDG": (-0.35, None), "LUG": (-0.5, None),
    "LDVG": (-0.35, None), "LVEC": (-0.45, -0.4), "LECO": (-0.35, -0.3), "LREM": ("party", "Q23731823"),
    "LREN": ("party", "Q23731823"), "LMDM": ("party", "Q587370"), "LHOR": (0.25, None), "LUDI": ("party", "Q82892"),
    "LUC": (0.1, None), "LDVC": (0.1, None), "LUMP": ("party", "Q173152"), "LLR": ("party", "Q20012759"),
    "LUD": (0.5, None), "LDVD": (0.45, None), "LDLF": ("party", "Q12962"), "LDSV": (0.7, 0.5),
    "LUDR": ("party", "Q127038760"), "LFN": ("party", "Q205150"), "LRN": ("party", "Q205150"),
    "LREC": ("party", "Q109932430"), "LUXD": (0.85, 0.7), "LEXD": (0.95, 0.8),
}


def _rows(url: str, encoding: str, delimiter: str):
    r = httpx.get(url, timeout=600.0, follow_redirects=True)
    r.raise_for_status()
    yield from csv.reader(io.StringIO(r.content.decode(encoding, errors="replace")), delimiter=delimiter)


def parse(year: int, rows) -> list[dict]:
    """[{year, commune, first_name, last_name, birth_date, nuance}] for every candidate with a known nuance."""
    rows = iter(rows)
    header = [h.strip().lstrip("﻿") for h in next(rows)]
    out = []
    if "NOMPSN" in header:  # elected-candidates file: one person per row, with birth date
        col = {h: i for i, h in enumerate(header)}
        for r in rows:
            nuance = r[col["CODE_NUANCE_DE_LISTE"]].strip() if len(r) > col["CODE_NUANCE_DE_LISTE"] else ""
            if nuance in NUANCES:
                out.append({"year": year, "commune": None, "first_name": r[col["PREPSN"]].strip(),
                            "last_name": r[col["NOMPSN"]].strip(), "birth_date": r[col["DATNAIPSN"]].strip() or None,
                            "nuance": nuance})
        return out
    commune_col = next(i for i, h in enumerate(header) if h.startswith("Libell") and "commune" in h)
    # results files: one header group per list, repeated across the row
    start = header.index("Code Nuance") - (1 if year == 2020 else 0)  # 2020 groups start at "N.Pan."
    width = len([h for h in header if h]) - start
    nuance, last, first = (header.index(h) - start for h in ("Code Nuance", "Nom", "Prénom"))
    for r in rows:
        if len(r) <= commune_col:
            continue
        cells = [(start + k * width) for k in range((len(r) - start) // width + 1)]
        for li, fi, ni in [(g + last, g + first, g + nuance) for g in cells]:
            if ni < len(r) and r[ni].strip() in NUANCES and r[li].strip():
                out.append({"year": year, "commune": r[commune_col].strip(), "first_name": r[fi].strip(),
                            "last_name": r[li].strip(), "birth_date": None, "nuance": r[ni].strip()})
    return out


def fetch_all() -> list[dict]:
    return [x for year, (url, enc, delim) in FILES.items() for x in parse(year, _rows(url, enc, delim))]
