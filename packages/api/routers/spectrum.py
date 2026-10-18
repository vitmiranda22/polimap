from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select

from packages.api.routers.politicians import _current_term_subquery, _latest_scores
from packages.api.schemas import MapPoint
from packages.core.db import get_session
from packages.core.models.entities import Axis, Party, Person, VoteCast, VoteEvent

CURRENT_CONGRESS = 119  # 2025-2027

router = APIRouter(prefix="/v1/map", tags=["map"])


@router.get("", response_model=list[MapPoint])
def get_map(
    axis_x: str = Query("nominate_dim1"),
    axis_y: str = Query("nominate_dim2"),
    congress: int = Query(CURRENT_CONGRESS, ge=1, le=CURRENT_CONGRESS),
    model: str | None = Query(None, description="a score cohort, e.g. camara-svd-57; overrides congress"),
) -> list[MapPoint]:
    """The people a politician served alongside, each at their score on both axes.

    US (default): everyone who voted in one Congress, at their latest
    DW-NOMINATE score (scaled jointly across chambers and time).
    With `model` (e.g. one Brazilian legislature): everyone scored in that
    cohort, at that cohort's score.
    """
    with get_session() as session:
        axes = dict(session.execute(select(Axis.key, Axis.id).where(Axis.key.in_([axis_x, axis_y]))).all())
        if axis_x not in axes or axis_y not in axes:
            raise HTTPException(400, "unknown axis")
        sx, sy = _latest_scores(model), _latest_scores(model)
        term = _current_term_subquery()
        stmt = (
            select(Person.id, Person.full_name, Party.name.label("party_name"), sx.c.value.label("x"), sy.c.value.label("y"))
            .join(sx, (sx.c.person_id == Person.id) & (sx.c.axis_id == axes[axis_x]))
            .join(sy, (sy.c.person_id == Person.id) & (sy.c.axis_id == axes[axis_y]))
            .outerjoin(term, term.c.person_id == Person.id)
            .outerjoin(Party, Party.id == term.c.party_id)
        )
        if not model:
            served = (
                select(VoteCast.person_id)
                .join(VoteEvent, VoteEvent.id == VoteCast.vote_event_id)
                .where(
                    func.split_part(VoteEvent.source_ids["voteview"].astext, "-", 1).in_([f"H{congress}", f"S{congress}"])
                )
                .distinct()
            )
            stmt = stmt.where(Person.id.in_(served))
        rows = session.execute(stmt).all()
    return [MapPoint(id=r.id, full_name=r.full_name, party_name=r.party_name, x=float(r.x), y=float(r.y)) for r in rows]
