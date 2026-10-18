"""Party, most recent office and own ideologies for every politician on
Wikidata, plus each party's alignment and ideologies, so that everyone can be
placed on the one standard compass: left/right (x) and libertarian/
authoritarian (y), same scale and labels in every country.

Ideology and alignment values below are our own global mapping (-1..+1 on each
axis; None = says nothing about that axis). They use the international meaning
of each term, never a country's local usage ("liberal" is a US word for left
and a Brazilian word for right; here liberalism is economically centrist and
socially libertarian everywhere).
"""
import time
from datetime import date

from packages.ingest.connectors.wikidata_world import (
    _PEOPLE_WHERE,
    _date,
    _iri_tail,
    _literal,
    _query_tsv,
    slice_suffixes,
)

# (left/right, libertarian/authoritarian)
IDEOLOGIES: dict[str, tuple[float | None, float | None]] = {
    "Q121254": (-0.4, -0.1),    # social democracy
    "Q6186": (-0.9, 0.6),       # communism
    "Q6216": (0.1, -0.5),       # liberalism
    "Q7169": (0.6, 0.3),        # conservatism
    "Q7272": (-0.7, 0.1),       # socialism
    "Q189280": (-0.65, -0.2),   # democratic socialism
    "Q209158": (0.3, 0.2),      # Christian democracy
    "Q6235": (0.4, 0.5),        # nationalism
    "Q201712": (-0.3, -0.5),    # social liberalism
    "Q1414298": (0.6, 0.5),     # social conservatism
    "Q211930": (-0.95, 0.85),   # Marxism–Leninism
    "Q852739": (0.7, 0.6),      # national conservatism
    "Q821102": (-0.5, -0.3),    # progressivism
    "Q729119": (0.6, -0.3),     # economic liberalism
    "Q1043096": (0.5, -0.1),    # liberal conservatism
    "Q436860": (0.7, 0.5),      # right-wing populism
    "Q182121": (0.6, None),     # anti-communism
    "Q2855609": (-0.4, -0.2),   # environmentalism
    "Q7264": (-0.9, 0.3),       # Marxism
    "Q181133": (-0.95, 0.4),    # Trotskyism
    "Q216920": (None, -0.3),    # secularism
    "Q492050": (0.1, None),     # agrarianism
    "Q617609": (0.4, -0.2),     # conservative liberalism
    "Q1661415": (-0.5, -0.4),   # green politics
    "Q204886": (None, -0.2),    # federalism
    "Q189746": (0.5, 0.8),      # Islamism
    "Q1202972": (-0.5, 0.4),    # left-wing nationalism
    "Q216669": (0.5, 0.5),      # monarchism
    "Q794394": (0.6, -0.6),     # classical liberalism
    "Q178598": (0.6, -0.9),     # libertarianism
    "Q7252": (-0.4, -0.3),      # feminism
    "Q389647": (-0.8, None),    # anti-capitalism
    "Q1144178": (-0.5, None),   # anti-imperialism
    "Q494792": (-0.1, -0.1),    # Third Way
    "Q7310": (0.95, 1.0),       # Nazism
    "Q6223": (0.9, 1.0),        # fascism
    "Q171174": (None, -0.5),    # direct democracy
    "Q59599": (0.2, 0.2),       # civic nationalism
    "Q11900614": (-0.6, 0.1),   # left-wing populism
    "Q167651": (-0.95, 0.9),    # Maoism
    "Q660018": (0.4, 0.0),      # national liberalism
    "Q275595": (-0.8, -0.2),    # eco-socialism
    "Q192125": (0.0, -0.4),     # liberal democracy
    "Q22649": (None, 0.6),      # antisemitism
    "Q1322213": (0.7, 0.6),     # Christian right
    "Q555887": (0.2, 0.4),      # economic nationalism
    "Q38352698": (0.8, 0.9),    # ultranationalism
    "Q2120936": (-0.9, 0.5),    # revolutionary socialism
    "Q58848": (-0.3, -0.4),     # pacifism
    "Q151250": (0.95, 1.0),     # neo-Nazism
    "Q188961": (None, -0.4),    # decentralization
    "Q3700346": (0.7, 0.5),     # opposition to immigration
    "Q162719": (0.7, -0.2),     # neoliberalism
    "Q6229": (None, 0.95),      # authoritarianism
    "Q739609": (-0.5, 0.1),     # Christian socialism
    "Q696116": (0.9, 0.95),     # neo-fascism
    "Q179073": (None, 0.2),     # protectionism
    "Q1369260": (-0.4, -0.4),   # minority rights
    "Q478004": (-0.3, None),    # anti-clericalism
    "Q192886": (0.3, 0.6),      # corporatism
    "Q2698984": (0.6, None),    # fiscal conservatism
    "Q2712657": (-0.95, 0.9),   # anti-revisionism
    "Q1080800": (-0.5, -0.1),   # Christian left
    "Q7174": (None, -0.3),      # democracy
    "Q1194747": (None, -0.3),   # constitutionalism
    "Q46158": (None, -0.3),     # humanism
    "Q5968650": (-0.5, 0.0),    # labourism
    "Q322294": (None, 0.7),     # statism
    "Q210189": (-0.5, -0.3),    # anti-fascism
    "Q18127879": (-0.95, 0.9),  # Marxism–Leninism–Maoism
    "Q250598": (0.8, -0.9),     # right-libertarianism
    "Q1321721": (-0.2, -0.5),   # green liberalism
    "Q2585032": (0.6, 0.3),     # conservatism in the United States
    "Q179121": (-0.9, 1.0),     # Stalinism
    "Q464555": (-0.2, 0.4),     # Peronism
    "Q637251": (0.7, 0.7),      # ethnic nationalism
    "Q278929": (0.9, 0.8),      # white nationalism
    "Q177266": (None, 0.8),     # militarism
    "Q1813600": (-0.4, 0.7),    # Nasserism
    "Q2582421": (-0.3, 0.9),    # Ba'athism
    "Q770215": (0.5, 0.4),      # Gaullism
    "Q589468": (-0.95, 1.0),    # Hoxhaism
    "Q590478": (-0.6, 0.4),     # African socialism
    "Q2466570": (0.7, 0.6),     # traditionalist conservatism
    "Q426": (-0.3, None),       # animal rights
    "Q8813": (-0.7, 0.5),       # Bolivarianism
    "Q130472842": (0.7, 0.4),   # right-wing antiglobalism
    "Q865354": (-0.9, 0.6),     # scientific socialism
    "Q943197": (0.5, 0.5),      # royalism
    "Q1554076": (-0.5, -0.3),   # political ecology
    "Q3664326": (None, -0.7),   # pirate politics
    "Q2981930": (-0.6, 0.1),    # agrarian socialism
    "Q11168082": (0.6, 0.5),    # cultural conservatism
    "Q24905525": (0.8, 0.7),    # Christian nationalism
    "Q700594": (0.6, 0.9),      # national syndicalism
    "Q2301091": (-0.6, 0.95),   # socialism with Chinese characteristics
    "Q1852084": (-0.8, -0.8),   # libertarian socialism
    "Q1129261": (0.6, 0.4),     # anti-abortion movement
    "Q853562": (0.7, -0.6),     # libertarian conservatism
    "Q310988": (None, -0.5),    # participatory democracy
    "Q324530": (None, 0.2),     # communitarianism
    "Q191057": (0.6, 0.9),      # Salafism
    "Q65352237": (0.6, 0.6),    # religious conservatism
    "Q8881": (-0.8, 0.4),       # socialism of the 21st century
    "Q206743": (-0.7, -0.1),    # Eurocommunism
}

# political alignment (P1387): left/right, and extremes lean authoritarian
ALIGNMENTS: dict[str, tuple[float, float | None]] = {
    "Q1129409": (-0.95, 0.6),   # far-left
    "Q15141601": (-0.85, None), # radical left
    "Q164597": (-0.6, None),    # left-wing
    "Q737014": (-0.3, None),    # centre-left
    "Q6587194": (0.0, None),    # centrism
    "Q844072": (0.3, None),     # centre-right
    "Q76074": (0.6, None),      # right-wing
    "Q204481": (0.95, 0.6),     # right-wing extremism
    "Q127869500": (0.95, 0.6),  # far-right
}

# One row per party, office or ideology statement; UNION keeps rows additive
# (a join would multiply parties x offices per person).
AFFILIATIONS_QUERY = (
    "SELECT ?p ?kind ?item ?start ?end ?label WHERE {{ "
    + _PEOPLE_WHERE
    + """
  {slice}
  {{ ?p p:P102 ?st . ?st ps:P102 ?item . BIND("party" AS ?kind)
     OPTIONAL {{ ?st pq:P580 ?start }} OPTIONAL {{ ?st pq:P582 ?end }} }}
  UNION
  {{ ?p p:P39 ?st . ?st ps:P39 ?item . BIND("office" AS ?kind)
     OPTIONAL {{ ?st pq:P580 ?start }} OPTIONAL {{ ?st pq:P582 ?end }}
     OPTIONAL {{ ?item rdfs:label ?en FILTER(LANG(?en) = "en") }}
     OPTIONAL {{ ?item rdfs:label ?mul FILTER(LANG(?mul) = "mul") }}
     BIND(COALESCE(?en, ?mul) AS ?label) }}
  UNION
  {{ ?p p:P39 ?st . ?st pq:P4100 ?item . BIND("group" AS ?kind)
     OPTIONAL {{ ?st pq:P580 ?start }} OPTIONAL {{ ?st pq:P582 ?end }} }}
  UNION
  {{ ?p wdt:P1142 ?item . BIND("ideology" AS ?kind) }}
}}"""
)

PARTIES_QUERY = """SELECT ?party ?en ?mul ?short ?align ?ideo WHERE {{
  VALUES ?party {{ {values} }}
  OPTIONAL {{ ?party rdfs:label ?en FILTER(LANG(?en) = "en") }}
  OPTIONAL {{ ?party rdfs:label ?mul FILTER(LANG(?mul) = "mul") }}
  OPTIONAL {{ ?party wdt:P1813 ?short }}
  OPTIONAL {{ ?party wdt:P1387 ?align }}
  OPTIONAL {{ ?party wdt:P1142 ?ideo }}
}}"""

_SLICE_TARGET = 1500  # people per query; each brings many office rows


def pick_current(statements: list[tuple[str, date | None, date | None]]) -> str | None:
    """The ongoing statement (no end date) with the latest start, else the one
    that ended last."""
    if not statements:
        return None
    ongoing = [s for s in statements if s[2] is None]
    if ongoing:
        return max(ongoing, key=lambda s: s[1] or date.min)[0]
    return max(statements, key=lambda s: s[2] or date.min)[0]


def position(ideologies: set[str], alignment: str | None = None) -> tuple[float | None, float | None, str | None]:
    """(left/right, authority, basis): left/right from the stated alignment when
    there is one, else the mean of mapped ideologies; authority from ideologies,
    else an extreme alignment."""
    mapped = [IDEOLOGIES[i] for i in ideologies if i in IDEOLOGIES]
    lrs = [v[0] for v in mapped if v[0] is not None]
    auths = [v[1] for v in mapped if v[1] is not None]
    lr = auth = None
    basis = None
    if alignment in ALIGNMENTS:
        lr, auth = ALIGNMENTS[alignment]
        basis = "alignment"
    elif lrs:
        lr = sum(lrs) / len(lrs)
        basis = "ideologies"
    if auths:
        auth = sum(auths) / len(auths)
    return lr, auth, basis


def parse_affiliations(rows: list[list[str]]) -> dict[str, dict]:
    """{person qid: {party (else parliamentary group), office, ideologies}}"""
    raw: dict[str, dict] = {}
    for p, kind, item, start, end, label in rows:
        entry = raw.setdefault(_iri_tail(p), {"party": [], "group": [], "office": [], "ideologies": set()})
        kind = _literal(kind)
        if kind == "ideology":
            entry["ideologies"].add(_iri_tail(item))
        elif kind in ("party", "group"):
            entry[kind].append((_iri_tail(item), _date(start), _date(end)))
        elif kind == "office" and (name := _literal(label)):
            entry["office"].append((name[:1].upper() + name[1:], _date(start), _date(end)))
    return {
        # the parliamentary group they sat with stands in when no party is recorded
        qid: {"party": pick_current(e["party"]) or pick_current(e["group"]), "office": pick_current(e["office"]),
              "ideologies": e["ideologies"]}
        for qid, e in raw.items()
    }


def fetch_affiliations(country_qid: str, expected: int) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for suffix in slice_suffixes(expected, _SLICE_TARGET):
        slice_filter = f'FILTER(STRENDS(STR(?p), "{suffix}"))' if suffix else ""
        out.update(parse_affiliations(_query_tsv(AFFILIATIONS_QUERY.format(country=country_qid, slice=slice_filter))))
        time.sleep(1)
    return out


def fetch_parties(qids: list[str]) -> dict[str, dict]:
    """{party qid: {name, short_name, left_right, authority, basis}}"""
    out: dict[str, dict] = {}
    for start in range(0, len(qids), 200):
        batch = qids[start : start + 200]
        info: dict[str, dict] = {}
        rows = _query_tsv(PARTIES_QUERY.format(values=" ".join(f"wd:{q}" for q in batch)))
        for party, en, mul, short, align, ideo in rows:
            e = info.setdefault(_iri_tail(party), {"name": None, "short": None, "align": None, "ideos": set()})
            e["name"] = e["name"] or _literal(en) or _literal(mul)
            e["short"] = e["short"] or _literal(short)
            e["align"] = e["align"] or (_iri_tail(align) if align.startswith("<") else None)
            if ideo.startswith("<"):
                e["ideos"].add(_iri_tail(ideo))
        for qid, e in info.items():
            if not e["name"]:
                continue
            lr, auth, basis = position(e["ideos"], e["align"])
            out[qid] = {"name": e["name"], "short_name": e["short"], "left_right": lr, "authority": auth, "basis": basis}
        time.sleep(1)
    return out
