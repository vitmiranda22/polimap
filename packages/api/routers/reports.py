import uuid
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text

from packages.core.db import get_session

router = APIRouter(prefix="/v1/reports", tags=["reports"])


class ReportIn(BaseModel):
    """An error report from a reader. Untrusted input: lengths are capped, and
    it's only ever stored and shown back as plain text."""
    person_id: UUID | None = None
    page: str | None = Field(None, max_length=300)
    message: str = Field(min_length=5, max_length=2000)
    contact: str | None = Field(None, max_length=200)


@router.post("", status_code=201)
def create_report(report: ReportIn) -> dict:
    with get_session() as session:
        if report.person_id and not session.execute(
            text("SELECT 1 FROM person WHERE id = :p"), {"p": report.person_id}
        ).first():
            raise HTTPException(404, "politician not found")
        session.execute(
            text("INSERT INTO report (id, person_id, page, message, contact) VALUES (:id, :p, :page, :m, :c)"),
            {"id": uuid.uuid4(), "p": report.person_id, "page": report.page,
             "m": report.message.strip(), "c": (report.contact or "").strip() or None},
        )
        session.commit()
    return {"ok": True}
