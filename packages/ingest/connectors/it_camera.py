"""Italy's Chamber of Deputies: final votes on whole bills (votazione finale,
not secret) in the 18th and 19th legislatures, with every deputy's vote, from
the Chamber's linked open data (dati.camera.it SPARQL). The Chamber votes
electronically on every article and amendment (~40,000 votes a legislature);
final votes are the ones that decide a law. Deputies carry the Chamber's own
number, which Wikidata stores as P1341."""
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from html import unescape

import httpx

ENDPOINT = "https://dati.camera.it/sparql"
WIKIDATA_PROP = "P1341"
OCD = "http://dati.camera.it/ocd/"
LEGISLATURES = {"18": (date(2018, 3, 23), date(2022, 10, 12)), "19": (date(2022, 10, 13), None)}
_OPTIONS = {"Favorevole": "yes", "Contrario": "no", "Astensione": "abstain"}
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; politician data importer)"}


def _query(sparql: str) -> list[dict]:
    for attempt in range(6):
        try:
            r = httpx.get(ENDPOINT, params={"query": sparql, "format": "json"}, headers=_HEADERS, timeout=180.0)
            if r.status_code == 200:
                return [{k: v["value"] for k, v in b.items()} for b in r.json()["results"]["bindings"]]
        except (httpx.TransportError, ValueError):
            pass
        time.sleep(5 * 2**attempt)
    raise RuntimeError("camera: SPARQL endpoint unavailable")


def member_number(deputy_uri: str) -> str:
    """'.../deputato.rdf/d307822_19' -> '307822' (the same person keeps it across legislatures)"""
    return deputy_uri.rsplit("/d", 1)[-1].split("_")[0]


def _final_votes(leg: str) -> list[dict]:
    return _query(f"""SELECT ?v ?date ?title ?ok ?bill WHERE {{
      ?v a <{OCD}votazione> ; <{OCD}rif_leg> <{OCD}legislatura.rdf/repubblica_{leg}> ;
         <{OCD}votazioneFinale> ?final ; <{OCD}votazioneSegreta> ?secret ; <{OCD}approvato> ?ok ;
         <http://purl.org/dc/elements/1.1/date> ?date ; <http://purl.org/dc/elements/1.1/title> ?title
      OPTIONAL {{ ?v <{OCD}rif_attoCamera> ?atto . ?atto <http://purl.org/dc/elements/1.1/title> ?bill }}
      FILTER(STR(?final) = "1" && STR(?secret) = "0") }}""")  # typed literals: compare as text


def bill_title(raw: str | None) -> str | None:
    """'BRAGA ed altri: "Istituzione di una Commissione ..." (80)' -> 'Istituzione di una Commissione ...'"""
    if not raw:
        return None
    text = unescape(raw).strip()
    quoted = re.search(r'"(.+)"', text, re.S)
    return " ".join((quoted.group(1) if quoted else text).split())


def _deputies(leg: str) -> dict[str, str]:
    rows = _query(f"""SELECT ?d ?fn ?sn WHERE {{ ?d a <{OCD}deputato> ; <{OCD}rif_leg> <{OCD}legislatura.rdf/repubblica_{leg}> ;
      <http://xmlns.com/foaf/0.1/firstName> ?fn ; <http://xmlns.com/foaf/0.1/surname> ?sn }}""")
    return {member_number(r["d"]): f"{r['fn'].title()} {r['sn'].title()}" for r in rows}


def _votes(vote_uri: str) -> list[dict]:
    return _query(f"""SELECT ?d ?type ?group WHERE {{ ?x <{OCD}rif_votazione> <{vote_uri}> ; <{OCD}rif_deputato> ?d ;
      <http://purl.org/dc/elements/1.1/type> ?type . OPTIONAL {{ ?x <{OCD}siglaGruppo> ?group }} }}""")


def fetch_all() -> tuple[list[dict], list[dict]]:
    events, casts = [], []
    for leg in LEGISLATURES:
        names = _deputies(leg)
        finals = list({f["v"]: f for f in _final_votes(leg)}.values())  # a vote with two titles comes back twice
        with ThreadPoolExecutor(max_workers=4) as pool:
            for v, rows in zip(finals, pool.map(lambda f: _votes(f["v"]), finals)):
                vid = v["v"].rsplit("/", 1)[-1]
                d = v["date"]
                events.append({"id": vid, "date": date(int(d[:4]), int(d[4:6]), int(d[6:8])), "question": v["title"],
                               # the vote's own title is just "Votazione finale PDL n. 80"
                               "description": bill_title(v.get("bill")), "result": "Passed" if v["ok"] == "1" else "Failed"})
                casts += [{"event_id": vid, "member_id": member_number(r["d"]), "option": _OPTIONS[r["type"]],
                           "name": names.get(member_number(r["d"])) or member_number(r["d"]), "party": r.get("group")}
                          for r in rows if r["type"] in _OPTIONS]
        print(f"camera: legislature {leg}: {len(finals)} final votes, {len(casts)} votes so far")
    return events, casts
