import uuid

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from packages.api.guard import check_rate, client_hash
from packages.core.db import get_session

router = APIRouter(prefix="/v1/suggestions", tags=["suggestions"])


class SuggestionIn(BaseModel):
    """A politician a reader says is missing. Nothing is published from it: the
    monthly update looks the name up on Wikidata and lists it for review."""
    name: str = Field(min_length=3, max_length=150)
    country: str | None = Field(None, max_length=80)
    link: str | None = Field(None, max_length=300)
    note: str | None = Field(None, max_length=1000)
    contact: str | None = Field(None, max_length=200)
    website: str | None = Field(None, max_length=200)  # honeypot: hidden from people, filled by bots


def _clean(s: str | None) -> str | None:
    return (" ".join(s.split()) or None) if s else None


@router.post("", status_code=201)
def create_suggestion(s: SuggestionIn, request: Request) -> dict:
    if s.website:
        return {"ok": True}  # a bot: look successful, store nothing
    ip_hash = client_hash(request)
    with get_session() as session:
        check_rate(session, "suggestion", ip_hash, per_ip_hour=10, site_hour=300)
        # one row per name per sender, so the review report can count distinct senders
        session.execute(
            text("INSERT INTO suggestion (id, name, country, link, note, contact, ip_hash) "
                 "SELECT :id, :n, :c, :l, :note, :contact, :h WHERE NOT EXISTS "
                 "(SELECT 1 FROM suggestion WHERE lower(name) = lower(:n) AND ip_hash = :h)"),
            {"id": uuid.uuid4(), "n": _clean(s.name), "c": _clean(s.country), "l": _clean(s.link),
             "note": (s.note or "").strip() or None, "contact": _clean(s.contact), "h": ip_hash},
        )
        session.commit()
    return {"ok": True}
