"""Looks up the politicians readers suggest. A name (or the Wikipedia/Wikidata
link they gave) is searched among humans on Wikidata. A candidate is a
politician if Wikidata lists that occupation (P106 Q82955). Someone with only a
position held (P39) is an "office holder" for review: positions include
bishops and newsroom editors too. A troll's made-up name or a celebrity ends up
"not found" or "not a politician" in the review report instead of on the site."""
import re
import time
from urllib.parse import quote, unquote, urlparse

import httpx

API = "https://www.wikidata.org/w/api.php"
_HEADERS = {"User-Agent": "Polimap/0.1 (politician data importer; https://github.com/polimap)"}
POLITICIAN = "Q82955"
_GENDERS = {"Q6581072": "female", "Q1052281": "female", "Q6581097": "male", "Q2449503": "male"}  # as wikidata_world


def _get(url: str, params: dict) -> dict:
    for attempt in range(5):
        try:
            r = httpx.get(url, params={**params, "format": "json"}, headers=_HEADERS, timeout=60.0, follow_redirects=True)
            if r.status_code == 200:
                return r.json()
        except (httpx.TransportError, ValueError):
            pass
        time.sleep(5 * 2**attempt)
    return {}


def qid_from_link(link: str | None) -> str | None:
    """A Wikidata QID from a wikidata.org or *.wikipedia.org link, else None."""
    if not link:
        return None
    url = urlparse(link if "://" in link else f"https://{link}")
    host = url.netloc.lower()
    if host.endswith("wikidata.org"):
        m = re.search(r"\b(Q\d+)\b", url.path + "?" + url.query)
        return m.group(1) if m else None
    if re.fullmatch(r"[a-z-]+(\.m)?\.wikipedia\.org", host) and url.path.startswith("/wiki/"):
        pages = _get(f"https://{host.replace('.m.', '.')}/w/api.php",  # mobile links: pt.m.wikipedia.org
                     {"action": "query", "prop": "pageprops", "ppprop": "wikibase_item", "redirects": 1,
                      "titles": unquote(url.path[len("/wiki/"):])})
        for page in pages.get("query", {}).get("pages", {}).values():
            return page.get("pageprops", {}).get("wikibase_item")
    return None


def search_humans(name: str, limit: int = 8) -> list[str]:
    """QIDs of humans whose name matches, in any language (Wikidata's own search)."""
    found = _get(API, {"action": "query", "list": "search", "srnamespace": 0, "srlimit": limit,
                       "srsearch": f"haswbstatement:P31=Q5 {name}"})
    return [hit["title"] for hit in found.get("query", {}).get("search", [])]


def _ids(claims: dict, prop: str) -> list[str]:
    return [c["mainsnak"]["datavalue"]["value"]["id"] for c in claims.get(prop, [])
            if c.get("mainsnak", {}).get("datavalue", {}).get("type") == "wikibase-entityid"]


def _label(entity: dict) -> str | None:
    labels = entity.get("labels", {})
    return (labels.get("en") or labels.get("mul") or next(iter(labels.values()), {})).get("value")


def describe(qids: list[str]) -> list[dict]:
    """[{qid, label, description, human, politician, office, countries (QIDs), positions (labels), birth, gender, image}]"""
    if not qids:
        return []
    entities = _get(API, {"action": "wbgetentities", "ids": "|".join(qids[:50]), "props": "labels|descriptions|claims",
                          "languages": "en|mul"}).get("entities", {})
    out = []
    for qid in qids:
        e = entities.get(qid)
        if not e or "missing" in e:
            continue
        claims = e.get("claims", {})
        image = next((c["mainsnak"]["datavalue"]["value"] for c in claims.get("P18", []) if c.get("mainsnak", {}).get("datavalue")), None)
        birth = next((c["mainsnak"]["datavalue"]["value"]["time"][1:11] for c in claims.get("P569", [])
                      if c.get("mainsnak", {}).get("datavalue")), None)
        out.append({
            "qid": qid, "label": _label(e), "description": e.get("descriptions", {}).get("en", {}).get("value"),
            "human": "Q5" in _ids(claims, "P31"), "politician": POLITICIAN in _ids(claims, "P106"), "office": bool(claims.get("P39")),
            "countries": _ids(claims, "P27"), "positions": _ids(claims, "P39")[:6], "birth": birth,
            "gender": next((_GENDERS.get(g, "other") for g in _ids(claims, "P21")), None),
            "image": f"http://commons.wikimedia.org/wiki/Special:FilePath/{quote(image.replace(' ', '_'))}" if image else None,
        })
    # position QIDs -> readable names for the report
    pos = sorted({p for c in out for p in c["positions"]})
    names = {q: _label(v) or q for q, v in _get(API, {"action": "wbgetentities", "ids": "|".join(pos[:50]), "props": "labels",
                                                     "languages": "en|mul"}).get("entities", {}).items()} if pos else {}
    for c in out:
        c["positions"] = [names.get(p, p) for p in c["positions"]]
    return out


def _fold(s: str) -> str:  # name/country comparison ignoring case and spacing
    return " ".join(s.casefold().split())


def classify(country: str | None, candidates: list[dict], countries: dict[str, tuple[str, str]],
             listed: set[str]) -> tuple[str, dict | None]:
    """(status, chosen candidate). countries: {country QID: (iso2, name)};
    listed: QIDs already on Polimap. Status is one of found | listed |
    ambiguous | office_holder | not_politician | not_found."""
    politicians = [c for c in candidates if c["human"] and c["politician"]]
    if not politicians:
        offices = [c for c in candidates if c["human"] and c["office"]]
        if offices:
            return "office_holder", offices[0] if len(offices) == 1 else None
        return ("not_politician" if any(c["human"] for c in candidates) else "not_found"), None
    if country:
        hint = _fold(country)
        in_country = [c for c in politicians
                      if any(hint in (_fold(countries.get(q, ("", ""))[0]), _fold(countries.get(q, ("", ""))[1])) for q in c["countries"])]
        politicians = in_country or politicians  # an unrecognised spelling ("Brasil") doesn't rule anyone out
    if len(politicians) > 1:  # common names: never guess, the reviewer picks
        return "ambiguous", None
    chosen = politicians[0]
    return ("listed" if chosen["qid"] in listed else "found"), chosen
