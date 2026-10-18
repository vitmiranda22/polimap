"""US executive orders and proclamations since 1994, from the Federal
Register API (federalregister.gov, public, no key). A president's own
decisions, as opposed to laws Congress passed."""
import time
from datetime import date

import httpx

API = "https://www.federalregister.gov/api/v1/documents.json"
FIRST_YEAR = 1994
_KINDS = {"executive_order": "EO", "proclamation": "Proc."}


def fetch_year(year: int) -> list[dict]:
    """[{kind, number, title, signing_date, url, source_id}] signed in that year."""
    out = []
    for kind, prefix in _KINDS.items():
        url: str | None = API
        params: dict | None = {
            "conditions[type][]": "PRESDOCU",
            "conditions[presidential_document_type][]": kind,
            "conditions[signing_date][year]": year,
            "fields[]": ["title", "signing_date", "executive_order_number", "proclamation_number", "html_url", "document_number"],
            "per_page": 1000,
            "order": "oldest",
        }
        while url:
            for attempt in range(5):
                response = httpx.get(url, params=params, timeout=60.0)
                if response.status_code not in (429, 500, 502, 503):
                    break
                time.sleep(10 * 2**attempt)
            response.raise_for_status()
            data = response.json()
            for d in data.get("results", []):
                if not d.get("signing_date") or not d.get("title"):
                    continue
                number = d.get("executive_order_number") or d.get("proclamation_number")
                out.append({
                    "kind": kind,
                    "number": f"{prefix} {number}" if number else None,
                    "title": d["title"],
                    "signing_date": date.fromisoformat(d["signing_date"]),
                    "url": d.get("html_url"),
                    "source_id": d["document_number"],
                })
            url, params = data.get("next_page_url"), None  # next_page_url carries the query
    return out
