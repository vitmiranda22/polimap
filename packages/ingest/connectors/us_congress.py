import time
from collections.abc import Iterator
from datetime import date, datetime

import httpx

from packages.core.db import settings
from packages.core.schemas.canonical import CanonicalBill, CanonicalSponsorship
from packages.ingest.connectors.base import RawRecord

API_BASE = "https://api.congress.gov/v3"
CURRENT_CONGRESS = 119  # 2025-2027; bump each new Congress
FIRST_CONGRESS_COVERED = 93  # Congress.gov's bill data starts in 1973

_WEB_TYPE = {
    "HR": "house-bill", "S": "senate-bill", "HRES": "house-resolution", "SRES": "senate-resolution",
    "HJRES": "house-joint-resolution", "SJRES": "senate-joint-resolution",
    "HCONRES": "house-concurrent-resolution", "SCONRES": "senate-concurrent-resolution",
}


def web_url(congress: int, bill_type: str, number: str) -> str | None:
    """The public congress.gov page (the API only returns API URLs)."""
    kind = _WEB_TYPE.get(bill_type.upper())
    if kind is None:
        return None
    suffix = "th" if 10 <= congress % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(congress % 10, "th")
    return f"https://www.congress.gov/bill/{congress}{suffix}-congress/{kind}/{number}"


def _get_with_retry(client: httpx.Client, url: httpx.URL, attempts: int = 4) -> httpx.Response:
    """Congress.gov is slow and occasionally times out or 5xx's; one bad page
    shouldn't end an import of thousands."""
    for attempt in range(attempts):
        try:
            response = client.get(url)
            if response.status_code not in (429, 500, 502, 503, 504):
                return response
        except httpx.TransportError:
            if attempt == attempts - 1:
                raise
        time.sleep(5 * 2**attempt)
    return response


def _paginate(url: str, key: str, extra: dict[str, str] | None = None) -> Iterator[RawRecord]:
    api_key = settings.congress_gov_api_key
    page_url: str | None = str(
        httpx.URL(url).copy_merge_params({"format": "json", "limit": "250", **(extra or {})})
    )
    with httpx.Client(timeout=30.0) as client:
        while page_url is not None:
            # Merge the key into the URL itself: httpx's params= *replaces* the
            # query string, which dropped the "next" link's offset and looped forever.
            response = _get_with_retry(client, httpx.URL(page_url).copy_merge_params({"api_key": api_key}))
            response.raise_for_status()
            payload = response.json()
            for item in payload.get(key, []):
                yield RawRecord(item)
            page_url = payload.get("pagination", {}).get("next")


class USCongressConnector:
    source_key = "us_congress"

    def __init__(self, congress: int = CURRENT_CONGRESS) -> None:
        self.congress = congress

    def fetch(self, since: datetime | None = None) -> Iterator[RawRecord]:
        extra = {"sort": "updateDate desc"}
        if since is not None:
            extra["fromDateTime"] = since.strftime("%Y-%m-%dT%H:%M:%SZ")
        return _paginate(f"{API_BASE}/bill/{self.congress}", "bills", extra)

    def fetch_member_sponsored(self, bioguide_id: str) -> Iterator[RawRecord]:
        """Every bill the member sponsored, across all Congresses since 1973."""
        return _paginate(f"{API_BASE}/member/{bioguide_id}/sponsored-legislation", "sponsoredLegislation")

    def fetch_laws(self, congress: int) -> Iterator[RawRecord]:
        """Every bill that became law in a Congress."""
        return _paginate(f"{API_BASE}/law/{congress}", "bills")

    def fetch_bill_detail(self, bill_type: str, number: str) -> RawRecord:
        """Bill list rows omit sponsors; the detail record has them, but cosponsors
        are only a {count, url} pointer there, so they're fetched and inlined as
        {"items": [...]} for normalize().
        """
        bill_url = f"{API_BASE}/bill/{self.congress}/{bill_type.lower()}/{number}"
        response = httpx.get(bill_url, params={"api_key": settings.congress_gov_api_key, "format": "json"}, timeout=30.0)
        response.raise_for_status()
        bill = response.json()["bill"]
        has_cosponsors = bill.get("cosponsors", {}).get("count", 0) > 0
        bill["cosponsors"] = {"items": list(_paginate(f"{bill_url}/cosponsors", "cosponsors")) if has_cosponsors else []}
        return RawRecord(bill)

    def normalize(
        self, raw: RawRecord
    ) -> list[CanonicalBill | CanonicalSponsorship]:
        bill_type = raw["type"].lower()
        number = str(raw["number"])
        congress = raw["congress"]
        external_id = f"{bill_type}{number}-{congress}"

        introduced_date: date | None = None
        if raw.get("introducedDate"):
            introduced_date = date.fromisoformat(raw["introducedDate"])

        summary = None
        summaries = raw.get("summaries")
        if isinstance(summaries, dict) and summaries.get("count", 0) > 0:
            summary = summaries.get("text")

        source_ids = {"congress_gov": f"{congress}-{bill_type}-{number}"}
        latest_action = raw.get("latestAction") or {}  # the API sometimes sends null, not a missing key
        enacted_date: date | None = None
        laws = raw.get("laws") or []
        if laws:  # only items from the law list carry this
            source_ids["law_number"] = laws[0]["number"]
            if latest_action.get("actionDate"):
                enacted_date = date.fromisoformat(latest_action["actionDate"])
        policy_area = (raw.get("policyArea") or {}).get("name")

        entities: list[CanonicalBill | CanonicalSponsorship] = [
            CanonicalBill(
                external_id=external_id,
                chamber="Senate" if bill_type.startswith("s") else "House",
                congress=int(congress),
                title=raw["title"],
                summary=summary,
                introduced_date=introduced_date,
                enacted_date=enacted_date,
                status=latest_action.get("text"),
                subjects=[policy_area] if policy_area else [],
                full_text_url=raw.get("legislationUrl") or web_url(int(congress), bill_type, number) or raw.get("url"),
                source_ids=source_ids,
            )
        ]

        for sponsor in raw.get("sponsors", []):
            entities.append(
                CanonicalSponsorship(
                    bill_external_id=external_id,
                    person_bioguide_id=sponsor["bioguideId"],
                    kind="sponsor",
                )
            )
        for cosponsor in raw.get("cosponsors", {}).get("items", []):
            entities.append(
                CanonicalSponsorship(
                    bill_external_id=external_id,
                    person_bioguide_id=cosponsor["bioguideId"],
                    kind="cosponsor",
                )
            )

        return entities
