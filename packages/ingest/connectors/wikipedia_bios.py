"""The opening paragraph of a politician's Wikipedia article (English if it
exists, else any other language edition), via the Wikidata and Wikipedia APIs.
Used to place people no structured source covers (party, votes)."""
import time

import httpx

_HEADERS = {"User-Agent": "Polimap/0.1 (politician data importer; https://github.com/polimap)"}


def _get(url: str, params: dict) -> dict:
    for attempt in range(6):
        try:
            r = httpx.get(url, params=params, headers=_HEADERS, timeout=60.0, follow_redirects=True)  # renamed editions redirect
            if r.status_code not in (429, 500, 502, 503, 504):
                r.raise_for_status()
                return r.json()
        except httpx.TransportError:
            pass
        time.sleep(5 * 2**attempt)
    raise RuntimeError(f"gave up on {url}")


def fetch_sitelinks(qids: list[str], prefer: dict[str, list[str]] | None = None) -> dict[str, tuple[str, str]]:
    """{qid: (language, title)}: the first of `prefer[qid]` languages that has an
    article (e.g. their country's own language), else English, else any edition."""
    out: dict[str, tuple[str, str]] = {}
    for start in range(0, len(qids), 50):
        data = _get("https://www.wikidata.org/w/api.php", {
            "action": "wbgetentities", "ids": "|".join(qids[start : start + 50]), "props": "sitelinks", "format": "json",
        })
        for qid, entity in data.get("entities", {}).items():
            links = {k: v["title"] for k, v in entity.get("sitelinks", {}).items()
                     if k.endswith("wiki") and k not in ("commonswiki", "specieswiki", "metawiki", "simplewiki")}
            wanted = [f"{lang.replace('-', '_')}wiki" for lang in (prefer or {}).get(qid, [])] + ["enwiki"]
            site = next((w for w in wanted if w in links), None)
            if site:
                out[qid] = (site[:-4].replace("_", "-"), links[site])
            elif links:
                site = sorted(links)[0]
                out[qid] = (site[:-4].replace("_", "-"), links[site])
    return out


def fetch_intros(lang: str, titles: list[str]) -> dict[str, str]:
    """{title: first ~5 sentences of the article, plain text}."""
    out: dict[str, str] = {}
    for start in range(0, len(titles), 20):  # extracts allows 20 titles per request
        data = _get(f"https://{lang}.wikipedia.org/w/api.php", {
            "action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1, "exsentences": 5,
            "exlimit": 20, "redirects": 1, "titles": "|".join(titles[start : start + 20]), "format": "json",
        })
        query = data.get("query", {})
        renamed = {r["to"]: r["from"] for r in query.get("redirects", []) + query.get("normalized", [])}
        for page in query.get("pages", {}).values():
            if page.get("extract"):
                title = page["title"]
                out[renamed.get(title, title)] = page["extract"]
    return out


def fetch_images(lang: str, titles: list[str]) -> dict[str, str]:
    """{title: lead image thumbnail URL} for the articles that have one."""
    out: dict[str, str] = {}
    for start in range(0, len(titles), 50):
        data = _get(f"https://{lang}.wikipedia.org/w/api.php", {
            "action": "query", "prop": "pageimages", "piprop": "thumbnail", "pithumbsize": 500, "pilimit": 50,
            "redirects": 1, "titles": "|".join(titles[start : start + 50]), "format": "json",
        })
        query = data.get("query", {})
        renamed = {r["to"]: r["from"] for r in query.get("redirects", []) + query.get("normalized", [])}
        for page in query.get("pages", {}).values():
            if page.get("thumbnail", {}).get("source"):
                out[renamed.get(page["title"], page["title"])] = page["thumbnail"]["source"]
    return out
