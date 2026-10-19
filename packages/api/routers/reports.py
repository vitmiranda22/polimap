import uuid
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from packages.api.guard import check_rate, client_hash
from packages.core.db import get_session

router = APIRouter(prefix="/v1/reports", tags=["reports"])


class ReportIn(BaseModel):
    """An error report from a reader. Untrusted input: lengths are capped, and
    it's only ever stored and shown back as plain text."""
    person_id: UUID | None = None
    page: str | None = Field(None, max_length=300)
    message: str = Field(min_length=5, max_length=2000)
    contact: str | None = Field(None, max_length=200)
    website: str | None = Field(None, max_length=200)  # honeypot: hidden from people, filled by bots


@router.post("", status_code=201)
def create_report(report: ReportIn, request: Request) -> dict:
    if report.website:
        return {"ok": True}  # a bot: look successful, store nothing
    ip_hash = client_hash(request)
    with get_session() as session:
        check_rate(session, "report", ip_hash, per_ip_hour=5, site_hour=200)
        if report.person_id and not session.execute(
            text("SELECT 1 FROM person WHERE id = :p"), {"p": report.person_id}
        ).first():
            raise HTTPException(404, "politician not found")
        session.execute(
            text("INSERT INTO report (id, person_id, page, message, contact, ip_hash) "
                 "VALUES (:id, :p, :page, :m, :c, :h)"),
            {"id": uuid.uuid4(), "p": report.person_id, "page": report.page,
             "m": report.message.strip(), "c": (report.contact or "").strip() or None, "h": ip_hash},
        )
        session.commit()
    return {"ok": True}
