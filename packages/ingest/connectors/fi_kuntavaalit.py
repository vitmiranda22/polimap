"""Every candidate in Finland's municipal elections (2017, 2021, 2025), from
the Ministry of Justice results service (tulospalvelu.vaalit.fi): name,
municipality, party and age, so an approximate birth year."""
import io
import zipfile

import httpx

URL = "https://tulospalvelu.vaalit.fi/KV-{year}/kv-{year}_ehd_maa.csv.zip"
YEARS = (2017, 2021, 2025)
# party code -> Wikidata QID (small local lists are left out)
PARTIES = {
    "KOK": "Q304191", "SDP": "Q499029", "VIHR": "Q196695", "PS": "Q634277", "VAS": "Q385927", "KESK": "Q506591",
    "RKP": "Q845537", "KD": "Q1138982", "LIBE": "Q23869988", "LIIK": "Q52157683", "VL": "Q108352242",
    "KRIP": "Q1459085", "SIN": "Q30337076",
}


def candidates(year: int) -> list[dict]:
    """[{first_name, last_name, municipality, party, birth_year}], one per candidate (the
    file repeats each candidate once per voting district)."""
    r = httpx.get(URL.format(year=year), timeout=600.0, follow_redirects=True)
    r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content))
    seen: dict[tuple, dict] = {}
    with z.open(z.namelist()[0]) as f:
        for line in io.TextIOWrapper(f, encoding="latin1"):
            p = [x.strip() for x in line.split(";")]
            if len(p) < 21 or p[11] not in PARTIES or not p[20].isdigit():
                continue
            key = (p[17], p[18], p[15])
            seen.setdefault(key, {"first_name": p[17], "last_name": p[18], "municipality": p[15],
                                  "party": p[11], "birth_year": year - int(p[20])})
    return list(seen.values())
