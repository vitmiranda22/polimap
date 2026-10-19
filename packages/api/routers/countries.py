from fastapi import APIRouter
from sqlalchemy import func, select, text

from packages.api.schemas import CountryOut
from packages.core.db import get_session
from packages.core.models.entities import Bill, Body, Country, Person, Score, Term, VoteEvent

router = APIRouter(prefix="/v1/countries", tags=["countries"])


@router.get("", response_model=list[CountryOut])
def list_countries() -> list[dict]:
    """Countries with politicians, largest first, and what each one covers. Read from the copy the
    monthly run stores (counting 750k people per request took 13s on the database), else computed."""
    with get_session() as session:
        stored = session.execute(text("SELECT data FROM insight WHERE key = 'country_list'")).scalar()
        return stored if stored else country_rows(session)


def country_rows(session) -> list[dict]:
    """The country list as stored JSON rows (dates as ISO text)."""
    counts = session.execute(
        select(Country.id, Country.iso2, Country.name, Country.continent, func.count(Person.id).label("n"))
        .join(Person, Person.country_id == Country.id)
        .group_by(Country.id)
        .order_by(func.count(Person.id).desc())
    ).all()
    # small tables (roll calls, bills, scores), so these stay cheap per request
    votes_since = dict(
        session.execute(
            select(Body.country_id, func.min(VoteEvent.date)).join(VoteEvent, VoteEvent.body_id == Body.id).group_by(Body.country_id)
        ).all()
    )
    # supranational bodies (European Parliament): their votes count for each member's own country
    abroad = {}
    body_since = {b: votes_since.get(c) for b, c in session.execute(select(Body.id, Body.country_id).where(Body.level == "supranational"))}
    for body_id, body_name, country_id in session.execute(
        select(Body.id, Body.name, Person.country_id).distinct()
        .join(Term, Term.body_id == Body.id)
        .join(Person, Person.id == Term.person_id)
        .where(Body.level == "supranational")
    ).all():
        since = body_since.get(body_id)
        if since and country_id not in votes_since:
            abroad[country_id] = body_name
            votes_since[country_id] = since
    with_bills = set(session.execute(select(Body.country_id).join(Bill, Bill.body_id == Body.id).distinct()).scalars())
    with_scores = set(
        session.execute(select(Person.country_id).join(Score, Score.person_id == Person.id).distinct()).scalars()
    )
    return [
        {"iso2": r.iso2, "name": r.name, "continent": r.continent, "politicians": r.n,
         "votes_since": votes_since[r.id].isoformat() if votes_since.get(r.id) else None, "votes_in": abroad.get(r.id),
         "has_spectrum": r.id in with_scores, "has_bills": r.id in with_bills}
        for r in counts
    ]



@router.get("/insights", tags=["insights"])
def list_insights() -> dict:
    """The home page charts, precomputed by the monthly run: {key: points}."""
    with get_session() as session:
        return {k: d for k, d in session.execute(text("SELECT key, data FROM insight")).all()}
