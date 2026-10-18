from collections.abc import Iterator
from datetime import date, datetime

import httpx

from packages.core.schemas.canonical import CanonicalParty, CanonicalPerson, CanonicalTerm
from packages.ingest.connectors.base import RawRecord

SPARQL_ENDPOINT = "https://query.wikidata.org/sparql"

# Every US House (Q13218630) or Senate (Q4416090) term on record, current and
# historical: P580/P582 are the position-held statement's start/end time
# qualifiers (end absent means still serving). Historical terms are in scope
# (not just currently-serving members), so no end-date filter is applied here.
US_CONGRESS_QUERY = """
SELECT ?person ?personLabel ?dob ?bioguide ?partyLabel ?image ?position ?start ?end WHERE {
  ?person p:P39 ?posStatement .
  ?posStatement ps:P39 ?position .
  VALUES ?position { wd:Q13218630 wd:Q4416090 }
  OPTIONAL { ?posStatement pq:P580 ?start . }
  OPTIONAL { ?posStatement pq:P582 ?end . }
  ?person wdt:P1157 ?bioguide .
  OPTIONAL { ?person wdt:P569 ?dob . }
  OPTIONAL { ?person wdt:P102 ?party . }
  OPTIONAL { ?person wdt:P18 ?image . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}
"""

# Presidents (Q11696) and vice presidents (Q11699). Bioguide is optional here:
# most presidents never sat in Congress, so they have none. "instance of human"
# (P31 Q5) is required because Wikidata also lists fictional presidents
# (Selina Meyer, Thor, a second fictional "Joe Biden").
US_EXECUTIVE_QUERY = """
SELECT ?person ?personLabel ?dob ?bioguide ?partyLabel ?image ?position ?start ?end WHERE {
  ?person wdt:P31 wd:Q5 .
  ?person p:P39 ?posStatement .
  ?posStatement ps:P39 ?position .
  VALUES ?position { wd:Q11696 wd:Q11699 }
  OPTIONAL { ?posStatement pq:P580 ?start . }
  OPTIONAL { ?posStatement pq:P582 ?end . }
  OPTIONAL { ?person wdt:P1157 ?bioguide . }
  OPTIONAL { ?person wdt:P569 ?dob . }
  OPTIONAL { ?person wdt:P102 ?party . }
  OPTIONAL { ?person wdt:P18 ?image . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}
"""

# position QID -> (chamber, term role)
_POSITIONS = {
    "Q13218630": ("House", "member"),
    "Q4416090": ("Senate", "member"),
    "Q11696": ("Executive", "head_of_state"),
    "Q11699": ("Executive", "vice_president"),
}


def _parse_date_binding(raw: RawRecord, key: str) -> date | None:
    """Wikidata represents an "unknown value" date (e.g. for long-dead 19th
    century members) as a blank-node URI, not a date literal, even though the
    binding is present — so presence alone isn't enough to parse it as a date.
    """
    binding = raw.get(key)
    if binding is None or binding.get("type") != "literal":
        return None
    try:
        return date.fromisoformat(binding["value"][:10])
    except ValueError:  # BCE years (bad data happens even on presidents' pages)
        return None


class WikidataConnector:
    source_key = "wikidata"

    def fetch(self, since: datetime | None = None) -> Iterator[RawRecord]:
        # Wikidata has no reliable incremental-query mechanism for this shape of
        # query; `since` is accepted for Connector-protocol compatibility but every
        # fetch is a full refresh of current members.
        for query in (US_CONGRESS_QUERY, US_EXECUTIVE_QUERY):
            response = httpx.get(
                SPARQL_ENDPOINT,
                params={"query": query},
                headers={
                    "Accept": "application/sparql-results+json",
                    "User-Agent": "Polimap/0.1 (https://github.com/polimap; dev@polimap.example)",
                },
                timeout=60.0,
            )
            response.raise_for_status()
            for binding in response.json()["results"]["bindings"]:
                yield RawRecord(binding)

    def normalize(
        self, raw: RawRecord
    ) -> list[CanonicalPerson | CanonicalParty | CanonicalTerm]:
        qid = raw["person"]["value"].rsplit("/", 1)[-1]
        full_name = raw["personLabel"]["value"]
        bioguide = raw.get("bioguide", {}).get("value")

        birth_date = _parse_date_binding(raw, "dob")
        photo_url = raw.get("image", {}).get("value")

        entities: list[CanonicalPerson | CanonicalParty | CanonicalTerm] = [
            CanonicalPerson(
                full_name=full_name,
                wikidata_qid=qid,
                birth_date=birth_date,
                photo_url=photo_url,
                source_ids={"bioguide": bioguide} if bioguide else {},
            )
        ]
        party_name = raw.get("partyLabel", {}).get("value")
        if party_name:
            entities.append(CanonicalParty(name=party_name))

        position_qid = raw["position"]["value"].rsplit("/", 1)[-1]
        if position_qid in _POSITIONS:
            chamber, role = _POSITIONS[position_qid]
            entities.append(
                CanonicalTerm(
                    person_bioguide_id=bioguide,
                    chamber=chamber,
                    role=role,
                    party_name=party_name,
                    start_date=_parse_date_binding(raw, "start"),
                    end_date=_parse_date_binding(raw, "end"),
                )
            )
        return entities
