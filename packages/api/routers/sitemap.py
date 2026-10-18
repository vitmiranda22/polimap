from fastapi import APIRouter, Query
from sqlalchemy import text

from packages.core.db import get_session

router = APIRouter(prefix="/v1/sitemap", tags=["sitemap"])

PAGE = 50_000  # the most URLs one sitemap file may list


@router.get("")
def sitemap_index() -> dict:
    """How many sitemap files the politician pages need, plus the country codes."""
    with get_session() as session:
        n = session.execute(text("SELECT count(*) FROM person")).scalar_one()
        countries = [r[0] for r in session.execute(text(
            "SELECT DISTINCT c.iso2 FROM country c JOIN person p ON p.country_id = c.id ORDER BY 1"))]
    return {"politician_pages": -(-n // PAGE), "countries": countries}


@router.get("/politicians")
def sitemap_politicians(page: int = Query(0, ge=0)) -> list[dict]:
    """One sitemap file's worth of politician ids (stable order), with when each changed."""
    with get_session() as session:
        rows = session.execute(text(
            "SELECT id, updated_at FROM person ORDER BY id LIMIT :n OFFSET :o"), {"n": PAGE, "o": page * PAGE}).all()
    return [{"id": str(r.id), "updated": r.updated_at.date().isoformat() if r.updated_at else None} for r in rows]
