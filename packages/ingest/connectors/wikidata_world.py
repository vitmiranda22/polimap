"""Every politician on Wikidata (occupation P106 = politician Q82955, and
instance of human P31 Q5 to exclude fictional characters), by citizenship
country (P27).

Uses the official endpoint (query.wikidata.org). It stops each query at 60s
but still answers HTTP 200 with the rows it had (a US-wide query returned 14k
of 102k people), so each country is counted first, fetched in slices by the
last digits of the Wikidata ID (small enough to finish well inside 60s), and
the slices must add up to the count exactly.
"""
import csv
import io
import math
import time
from datetime import date

import httpx

from packages.core.schemas.canonical import CanonicalPerson

ENDPOINT = "https://query.wikidata.org/sparql"
_SLICE_TARGET = 3000  # people per query; WDQS handles a few thousand rows in seconds
_HEADERS = {
    "Accept": "text/tab-separated-values",
    "User-Agent": "Polimap/0.1 (politician data importer; https://github.com/polimap)",
}

# Only countries with an ISO 3166-1 code (P297): historical states like the
# Soviet Union have none, so their politicians are reached only through a
# modern citizenship.
COUNTRIES_QUERY = """
SELECT ?c ?iso ?name WHERE {
  ?c wdt:P297 ?iso .
  OPTIONAL { ?c rdfs:label ?name FILTER(LANG(?name) = "en") }
}
"""

_PEOPLE_WHERE = "?p wdt:P106 wd:Q82955 ; wdt:P27 wd:{country} ; wdt:P31 wd:Q5 ."

COUNT_QUERY = "SELECT (COUNT(DISTINCT ?p) AS ?n) WHERE {{ " + _PEOPLE_WHERE + " }}"

# English label, falling back to Wikidata's language-neutral "mul" label. An
# any-language fallback multiplies rows per person.
PEOPLE_QUERY = (
    "SELECT ?p ?en ?mul ?dob ?image WHERE {{ "
    + _PEOPLE_WHERE
    + """
  {slice}
  OPTIONAL {{ ?p rdfs:label ?en FILTER(LANG(?en) = "en") }}
  OPTIONAL {{ ?p rdfs:label ?mul FILTER(LANG(?mul) = "mul") }}
  OPTIONAL {{ ?p wdt:P569 ?dob }}
  OPTIONAL {{ ?p wdt:P18 ?image }}
}}"""
)


def _query_tsv(query: str) -> list[list[str]]:
    # 429 when hit too often: wait (Retry-After if given) and retry. Dropped
    # connections and timeouts also happen on long runs; retry those too.
    for attempt in range(6):
        try:
            response = httpx.get(ENDPOINT, params={"query": query}, headers=_HEADERS, timeout=90.0)
        except httpx.TransportError as e:
            wait = 30 * 2**attempt
            print(f"  wikidata: {type(e).__name__}, retrying in {wait}s")
            time.sleep(wait)
            continue
        if response.status_code not in (429, 502, 503, 504):
            break
        retry_after = response.headers.get("Retry-After", "")
        wait = int(retry_after) if retry_after.isdigit() else 30 * 2**attempt
        print(f"  wikidata: HTTP {response.status_code}, waiting {wait}s")
        time.sleep(wait)
    else:
        raise RuntimeError("wikidata: gave up after 6 attempts")
    response.raise_for_status()
    # Values are N-Triples terms ("Name"@en), so quotes are content, not CSV quoting.
    rows = list(csv.reader(io.StringIO(response.text), delimiter="\t", quoting=csv.QUOTE_NONE))
    header = rows[0]
    # a query stopped at the time limit can end mid-row; the caller's count check
    # catches missing rows, this catches a mangled last one
    return [row for row in rows[1:] if len(row) == len(header)]


def _iri_tail(term: str) -> str:
    return term.strip("<>").rsplit("/", 1)[-1]


def _literal(term: str) -> str | None:
    """'"Bob \\"B\\" Lee"@en' -> 'Bob "B" Lee'. Non-literals (IRIs, the blank
    nodes Wikidata uses for 'unknown value') return None.
    """
    if not term.startswith('"'):
        return None
    value = term[1 : term.rindex('"')]
    return value.replace('\\"', '"').replace("\\\\", "\\")


def _date(term: str) -> date | None:
    value = _literal(term)
    if value is None:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:  # BCE years, year 0, malformed precision
        return None


def fetch_countries() -> list[dict]:
    """[{qid, iso2, name}] for every country with an ISO code."""
    countries = {}
    for c, iso, label in _query_tsv(COUNTRIES_QUERY):
        iso2 = _literal(iso)
        if iso2 and len(iso2) == 2:
            countries[iso2.upper()] = {"qid": _iri_tail(c), "iso2": iso2.upper(), "name": _literal(label) or iso2.upper()}
    return list(countries.values())


def count_people(country_qid: str) -> int:
    [[n]] = _query_tsv(COUNT_QUERY.format(country=country_qid))
    return int(_literal(n) or n)


def parse_people(rows: list[list[str]]) -> tuple[list[CanonicalPerson], int]:
    """Returns (people, distinct people in the response). People with neither
    an English nor a 'mul' name are dropped (unsearchable) but still counted, so
    the caller can compare the count against Wikidata's to detect a short read.
    """
    people: dict[str, CanonicalPerson] = {}
    seen: set[str] = set()
    for p, en, mul, dob, image in rows:
        qid = _iri_tail(p)
        if qid in seen:  # extra rows from multiple birth dates / photos
            continue
        seen.add(qid)
        name = _literal(en) or _literal(mul)
        if not name:
            continue
        people[qid] = CanonicalPerson(
            full_name=name,
            wikidata_qid=qid,
            birth_date=_date(dob),
            photo_url=image.strip("<>") or None,
        )
    return list(people.values()), len(seen)


def slice_suffixes(expected: int, target: int = _SLICE_TARGET) -> list[str]:
    """ID-suffix slices so each query returns about `target` people:
    none for small countries, '0'..'9' for ~30k, '00'..'99' beyond."""
    digits = max(0, math.ceil(math.log10(expected / target))) if expected > target else 0
    return [str(i).zfill(digits) for i in range(10**digits)] if digits else [""]


def fetch_people(country_qid: str, expected: int) -> tuple[list[CanonicalPerson], int]:
    """(people, distinct people returned); returned == expected means complete."""
    people: list[CanonicalPerson] = []
    returned = 0
    for suffix in slice_suffixes(expected):
        slice_filter = f'FILTER(STRENDS(STR(?p), "{suffix}"))' if suffix else ""
        batch, n = parse_people(_query_tsv(PEOPLE_QUERY.format(country=country_qid, slice=slice_filter)))
        people.extend(batch)
        returned += n
        time.sleep(1)  # WDQS etiquette: keep request rate low
    return people, returned


GENDER_QUERY = "SELECT ?p ?g WHERE {{ " + _PEOPLE_WHERE + " {slice} ?p wdt:P21 ?g . }}"
_GENDERS = {"Q6581072": "female", "Q1052281": "female", "Q6581097": "male", "Q2449503": "male"}  # incl. trans woman/man


def fetch_genders(country_qid: str, expected: int) -> dict[str, str]:
    """{person qid: female | male | other}"""
    out: dict[str, str] = {}
    for suffix in slice_suffixes(expected):
        slice_filter = f'FILTER(STRENDS(STR(?p), "{suffix}"))' if suffix else ""
        for p, g in _query_tsv(GENDER_QUERY.format(country=country_qid, slice=slice_filter)):
            out[_iri_tail(p)] = _GENDERS.get(_iri_tail(g), "other")
        time.sleep(1)
    return out
