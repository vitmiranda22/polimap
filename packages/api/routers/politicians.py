import base64
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import case, func, or_, select, text
from sqlalchemy.orm import aliased

from packages.api.schemas import (
    BillOut,
    CompassOut,
    PoliticianDetail,
    PoliticianListPage,
    PoliticianSummary,
    ScoreOut,
    StatsOut,
    TermOut,
    VoteCastOut,
)
from packages.core.db import get_session
from packages.core.models.entities import (
    Axis, Bill, Body, Country, Party, Person, Score, Sponsorship, Term, VoteCast, VoteEvent,
)

router = APIRouter(prefix="/v1/politicians", tags=["politicians"])

# party from Wikidata (person.party_id) for people without term rows
WikidataParty = aliased(Party)

US_HOUSE_ID = UUID("00000000-0000-0000-0000-000000000002")
US_SENATE_ID = UUID("00000000-0000-0000-0000-000000000003")
_CHAMBER_BODY = {"us-house": US_HOUSE_ID, "us-senate": US_SENATE_ID}


def _current_term_subquery():
    """One row per person: their term with no end_date (still serving), else
    their most recent by start_date. People now carry historical terms too
    (ARCHITECTURE.md §7 scope includes backlog, not just current members), so
    a plain join picks an arbitrary term — this picks the right one.
    """
    # an open-ended term older than 12 years is a missing end date on Wikidata, not a seat held today
    ongoing = Term.end_date.is_(None) & (func.coalesce(Term.start_date, func.current_date()) > func.current_date() - 365 * 12)
    return (
        select(Term)
        .distinct(Term.person_id)
        .order_by(
            Term.person_id,
            ongoing.desc(),  # current first
            Term.start_date.desc().nulls_last(),
        )
        .subquery()
    )


def _office_label(current_term):
    # President and VP share the "US Executive" body; the role tells them apart.
    # No ongoing term on record: their most recent office on Wikidata (Lula's
    # last term here is the Chamber, 1987-91; Wikidata says President).
    term_office = case(
        (current_term.c.role == "head_of_state", "US President"),
        (current_term.c.role == "vice_president", "US Vice President"),
        else_=Body.name,
    )
    return case(
        # US President/VP terms keep their label: the page's "Laws signed" keys off it
        (current_term.c.end_date.isnot(None) & current_term.c.role.notin_(["head_of_state", "vice_president"])
         & Person.office.isnot(None), Person.office),
        else_=func.coalesce(term_office, Person.office),
    ).label("chamber")


def _summary_query(current_term):
    return (
        select(
            Person.id,
            Person.full_name,
            Person.photo_url,
            _office_label(current_term),
            func.coalesce(Party.name, WikidataParty.name).label("party_name"),
            Country.name.label("country_name"),
        )
        .select_from(Person)
        .outerjoin(current_term, current_term.c.person_id == Person.id)
        .outerjoin(Body, Body.id == current_term.c.body_id)
        .outerjoin(Party, Party.id == current_term.c.party_id)
        .outerjoin(WikidataParty, WikidataParty.id == Person.party_id)
        .outerjoin(Country, Country.id == Person.country_id)
    )


@router.get("", response_model=PoliticianListPage)
def list_politicians(
    q: str | None = Query(None, description="Search by name (trigram match)"),
    country: str | None = Query(None, description="ISO 3166-1 alpha-2, e.g. US, BR"),
    body: str | None = Query(None, description="us-house | us-senate"),
    page_size: int = Query(25, le=100),
    cursor: str | None = None,
) -> PoliticianListPage:
    current_term = _current_term_subquery()
    stmt = _summary_query(current_term)

    if country:
        stmt = stmt.where(Country.iso2 == country.upper())
    if body:
        body_id = _CHAMBER_BODY.get(body)
        if body_id is None:
            raise HTTPException(400, f"unknown body '{body}'")
        stmt = stmt.where(current_term.c.body_id == body_id)

    if q:
        # Substring OR trigram-similar (pg_trgm "%", so "scott weiner" finds
        # Scott Wiener); exact substrings rank first. Ranked results are a
        # top-N suggestion list, so name-cursor paging doesn't apply.
        contains = Person.full_name.ilike(f"%{q}%")
        stmt = (
            stmt.where(or_(contains, Person.full_name.op("%")(q)))
            .order_by(contains.desc(), func.similarity(Person.full_name, q).desc(), Person.full_name)
            .limit(page_size)
        )
    else:
        if cursor:
            last_name = base64.urlsafe_b64decode(cursor.encode()).decode()
            stmt = stmt.where(Person.full_name > last_name)
        stmt = stmt.order_by(Person.full_name).limit(page_size + 1)

    with get_session() as session:
        rows = session.execute(stmt).all()

    next_cursor = None
    if len(rows) > page_size:
        rows = rows[:page_size]
        next_cursor = base64.urlsafe_b64encode(rows[-1].full_name.encode()).decode()

    items = [
        PoliticianSummary(
            id=r.id, full_name=r.full_name, photo_url=r.photo_url,
            chamber=r.chamber, party_name=r.party_name, country_name=r.country_name,
        )
        for r in rows
    ]
    return PoliticianListPage(items=items, next_cursor=next_cursor)


@router.get("/{person_id}", response_model=PoliticianDetail)
def get_politician(person_id: UUID) -> PoliticianDetail:
    current_term = _current_term_subquery()
    stmt = (
        select(
            Person.id,
            Person.full_name,
            Person.photo_url,
            Person.birth_date,
            Person.wikidata_qid,
            _office_label(current_term),
            func.coalesce(Party.name, WikidataParty.name).label("party_name"),
            Country.name.label("country_name"),
            current_term.c.start_date,
        )
        .select_from(Person)
        .outerjoin(current_term, current_term.c.person_id == Person.id)
        .outerjoin(Body, Body.id == current_term.c.body_id)
        .outerjoin(Party, Party.id == current_term.c.party_id)
        .outerjoin(WikidataParty, WikidataParty.id == Person.party_id)
        .outerjoin(Country, Country.id == Person.country_id)
        .where(Person.id == person_id)
    )
    with get_session() as session:
        row = session.execute(stmt).first()

    if row is None:
        raise HTTPException(404, "politician not found")

    return PoliticianDetail(
        id=row.id, full_name=row.full_name, photo_url=row.photo_url,
        birth_date=row.birth_date, wikidata_qid=row.wikidata_qid,
        chamber=row.chamber, party_name=row.party_name, country_name=row.country_name,
        start_date=row.start_date,
    )


@router.get("/{person_id}/votes", response_model=list[VoteCastOut])
def get_politician_votes(
    person_id: UUID, page_size: int = Query(100, le=500), offset: int = Query(0, ge=0)
) -> list[VoteCastOut]:
    stmt = (
        select(
            VoteEvent.id.label("vote_event_id"),
            VoteEvent.date,
            VoteEvent.question,
            VoteEvent.description,
            VoteEvent.source_ids["bill_number"].astext.label("bill_number"),
            VoteEvent.result,
            VoteCast.option,
        )
        .join(VoteEvent, VoteEvent.id == VoteCast.vote_event_id)
        .where(VoteCast.person_id == person_id)
        .order_by(VoteEvent.date.desc(), VoteEvent.id)
        .offset(offset)
        .limit(page_size)
    )
    with get_session() as session:
        rows = session.execute(stmt).all()

    return [
        VoteCastOut(
            vote_event_id=r.vote_event_id, date=r.date, question=r.question,
            description=r.description, bill_number=r.bill_number, result=r.result, option=r.option,
        )
        for r in rows
    ]


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _bill_out(b: Bill) -> BillOut:
    code, tail = b.external_id.rsplit("-", 1)
    split = len(code.rstrip("0123456789"))
    # Brazil numbers bills per year ("PL 4148/2023"), the US per Congress ("HR 1234 (118th Congress)")
    number = (f"{code[:split]} {code[split:]}/{tail}" if "camara" in (b.source_ids or {})
              else f"{code[:split].upper()} {code[split:]} ({_ordinal(int(tail))} Congress)")
    return BillOut(
        id=b.id,
        bill_number=number,
        title=b.title,
        introduced_date=b.introduced_date,
        enacted_date=b.enacted_date,
        law_number=(b.source_ids or {}).get("law_number"),
        status=b.status,
        policy_area=b.subjects[0] if b.subjects else None,
        url=b.full_text_url,
    )


@router.get("/{person_id}/bills", response_model=list[BillOut])
def get_politician_bills(
    person_id: UUID,
    page_size: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
    enacted: bool = Query(False, description="only bills that became law"),
) -> list[BillOut]:
    """Bills this person sponsored, newest first."""
    stmt = (
        select(Bill)
        .join(Sponsorship, Sponsorship.bill_id == Bill.id)
        .where(Sponsorship.person_id == person_id, Sponsorship.kind == "sponsor")
    )
    if enacted:
        stmt = stmt.where(Bill.enacted_date.isnot(None))
    stmt = stmt.order_by(Bill.introduced_date.desc().nulls_last(), Bill.id).offset(offset).limit(page_size)
    with get_session() as session:
        return [_bill_out(b) for b in session.execute(stmt).scalars()]


@router.get("/{person_id}/terms", response_model=list[TermOut])
def get_politician_terms(person_id: UUID) -> list[TermOut]:
    """Every office held, oldest first."""
    office = case(
        (Term.role == "head_of_state", "US President"),
        (Term.role == "vice_president", "US Vice President"),
        else_=Body.name,
    )
    stmt = (
        select(office.label("office"), Party.name.label("party_name"), Term.district, Term.start_date, Term.end_date)
        .join(Body, Body.id == Term.body_id)
        .outerjoin(Party, Party.id == Term.party_id)
        .where(Term.person_id == person_id)
        .order_by(Term.start_date.nulls_first())
    )
    with get_session() as session:
        return [TermOut(**r._mapping) for r in session.execute(stmt).all()]


@router.get("/{person_id}/stats", response_model=StatsOut)
def get_politician_stats(person_id: UUID) -> StatsOut:
    """Vote counts, how often they vote with their party, and bills.
    Party line: their last 300 yes/no votes, compared with the majority of
    members who share their current party (a long career's two years of votes
    was 360k rows to compare and 4-16s on the live database).
    """
    with get_session() as session:
        counts = session.execute(
            text(
                "SELECT count(*), count(*) FILTER (WHERE option='yes'), count(*) FILTER (WHERE option='no'), "
                "count(*) FILTER (WHERE option='absent'), min(e.date), max(e.date) "
                "FROM vote_cast vc JOIN vote_event e ON e.id = vc.vote_event_id WHERE vc.person_id = :p"
            ),
            {"p": person_id},
        ).one()
        party_line = session.execute(
            text(
                """
                WITH cur AS (
                    SELECT DISTINCT ON (person_id) person_id, party_id FROM term
                    ORDER BY person_id, end_date IS NULL DESC, start_date DESC NULLS LAST
                ),
                mine AS MATERIALIZED (
                    SELECT vc.vote_event_id, vc.option FROM vote_cast vc JOIN vote_event e ON e.id = vc.vote_event_id
                    WHERE vc.person_id = :p AND vc.option IN ('yes', 'no') ORDER BY e.date DESC LIMIT 300
                ),
                -- MATERIALIZED pins the order: everyone's votes on their few hundred roll
                -- calls first, then filter to party mates. Left to itself the planner
                -- looped over every party member ever x those roll calls (~6M lookups, 8s).
                calls AS MATERIALIZED (
                    SELECT vc.vote_event_id, vc.person_id, vc.option FROM mine m
                    JOIN vote_cast vc ON vc.vote_event_id = m.vote_event_id AND vc.option IN ('yes', 'no')
                ),
                maj AS (
                    SELECT c.vote_event_id,
                           CASE WHEN count(*) FILTER (WHERE c.option='yes') >= count(*) FILTER (WHERE c.option='no')
                                THEN 'yes' ELSE 'no' END AS side
                    FROM calls c JOIN cur ON cur.person_id = c.person_id
                    WHERE cur.party_id = (SELECT party_id FROM cur WHERE person_id = :p)
                    GROUP BY c.vote_event_id
                )
                SELECT round(100.0 * avg((mine.option = maj.side)::int), 1), count(*)
                FROM mine JOIN maj ON maj.vote_event_id = mine.vote_event_id
                """
            ),
            {"p": person_id},
        ).one() if counts[5] else (None, 0)
        bills = session.execute(
            select(func.count(), func.count(Bill.enacted_date))
            .select_from(Sponsorship)
            .join(Bill, Bill.id == Sponsorship.bill_id)
            .where(Sponsorship.person_id == person_id, Sponsorship.kind == "sponsor")
        ).one()
    return StatsOut(
        votes_total=counts[0], yes=counts[1], no=counts[2], missed=counts[3], first_vote=counts[4],
        party_line_pct=float(party_line[0]) if party_line[0] is not None else None, party_line_votes=party_line[1],
        bills_sponsored=bills[0], bills_enacted=bills[1],
    )


@router.get("/{person_id}/laws-signed", response_model=list[BillOut])
def get_laws_signed(
    person_id: UUID, page_size: int = Query(50, le=200), offset: int = Query(0, ge=0)
) -> list[BillOut]:
    """Laws enacted while this person was President (empty for everyone else).
    shortcut: enacted date approximates signing; vetoes overridden by Congress
    also count.
    """
    terms = (
        select(Term.start_date, Term.end_date)
        .where(Term.person_id == person_id, Term.role == "head_of_state", Term.start_date.isnot(None))
        .subquery()
    )
    stmt = (
        select(Bill)
        .join(terms, Bill.enacted_date.between(terms.c.start_date, func.coalesce(terms.c.end_date, func.current_date())))
        .order_by(Bill.enacted_date.desc(), Bill.id)
        .offset(offset)
        .limit(page_size)
    )
    with get_session() as session:
        return [_bill_out(b) for b in session.execute(stmt).scalars()]


def _latest_scores(model_version: str | None = None):
    """Most recent row per (person, axis, method): scores are append-only history.
    One run writes several legislatures at the same timestamp, so ties go to the
    later model_version (camara-svd-57 over -56). With model_version, only that
    cohort's rows (e.g. one Brazilian legislature) are considered.
    """
    stmt = select(Score)
    if model_version:
        stmt = stmt.where(Score.model_version == model_version)
    return (
        stmt.distinct(Score.person_id, Score.axis_id, Score.method)
        .order_by(Score.person_id, Score.axis_id, Score.method, Score.computed_at.desc(), Score.model_version.desc())
        .subquery()
    )


_VOTE_AXES = (UUID("00000000-0000-0000-0000-000000000101"), UUID("00000000-0000-0000-0000-000000000103"))
_LEFT_RIGHT = UUID("00000000-0000-0000-0000-000000000105")
_BIO_BASIS = "an AI reading of their Wikipedia biography (no votes or party on record)"
# estimate sources that aren't party/ideology labels, by model_version prefix
_SOURCE_BASIS = {
    "wikipedia-ai": _BIO_BASIS,
    "fr-elections": "the political label of their list in French municipal elections (Ministry of the Interior)",
}


def _source_basis(model_version: str) -> str | None:
    return next((text for prefix, text in _SOURCE_BASIS.items() if model_version.startswith(prefix)), None)
_AUTHORITY = UUID("00000000-0000-0000-0000-000000000106")
_VOTE_AXES_SQL = "('00000000-0000-0000-0000-000000000101', '00000000-0000-0000-0000-000000000103')"


@router.get("/{person_id}/compass", response_model=CompassOut)
def get_politician_compass(person_id: UUID) -> CompassOut:
    """x from their own roll-call votes when they have them, else estimated
    from party/ideology; y (libertarian/authoritarian) is always estimated,
    since votes don't measure it."""
    latest = _latest_scores()
    with get_session() as session:
        person = session.execute(select(Person.party_id).where(Person.id == person_id)).first()
        if person is None:
            raise HTTPException(404, "politician not found")
        # (axis, method) -> latest row; authority has an "estimate" (Wikidata) and a
        # "combined" (votes + Wikidata) version
        scores = {
            (r.axis_id, r.method): r
            for r in session.execute(
                select(latest.c.axis_id, latest.c.method, latest.c.value, latest.c.n_evidence, latest.c.model_version)
                .where(latest.c.person_id == person_id, latest.c.axis_id.in_([*_VOTE_AXES, _LEFT_RIGHT, _AUTHORITY]))
                .order_by(latest.c.computed_at)  # later rows win below
            )
        }
        party = session.get(Party, person.party_id) if person.party_id else None

    vote = next((scores[(a, "votes")] for a in _VOTE_AXES if (a, "votes") in scores), None)
    lr = scores.get((_LEFT_RIGHT, "estimate"))
    estimate, combined = scores.get((_AUTHORITY, "estimate")), scores.get((_AUTHORITY, "combined"))
    via_party = f"their party ({party.short_name or party.name})" if party else None

    if vote:
        x, x_basis = float(vote.value), f"their own roll-call votes ({vote.n_evidence:,} votes)" if vote.n_evidence else "their own roll-call votes"
    elif lr:
        x = float(lr.value)
        from_party = party is not None and party.position is not None and abs(float(party.position) - x) < 1e-9
        x_basis = (_source_basis(lr.model_version)
                   or (f"{via_party}, {party.position_basis}" if from_party else "their own recorded ideologies"))
    else:
        x, x_basis = None, None
    wikidata_basis = None
    if estimate:
        from_party = party is not None and party.authority is not None and abs(float(party.authority) - float(estimate.value)) < 1e-9
        wikidata_basis = (_source_basis(estimate.model_version)
                          or (f"{via_party}'s ideologies" if from_party else "their own recorded ideologies"))
    if combined:
        y = float(combined.value)
        y_basis = f"their record on {combined.n_evidence:,} votes and decisions about personal freedom vs state power" + (
            f", blended with {wikidata_basis}" if wikidata_basis else "")
    elif estimate:
        y, y_basis = float(estimate.value), wikidata_basis
    else:
        y, y_basis = None, None

    label = (vote is not None and party is not None and party.position is not None and party.authority is not None)
    return CompassOut(
        x=x, y=y, x_basis=x_basis, y_basis=y_basis,
        label_x=float(party.position) if label else None, label_y=float(party.authority) if label else None,
        label_party=(party.short_name or party.name) if label else None,
    )


@router.get("/{person_id}/scores", response_model=list[ScoreOut])
def get_politician_scores(person_id: UUID) -> list[ScoreOut]:
    latest = _latest_scores()
    stmt = (
        select(Axis.key, Axis.label, Axis.negative_pole, Axis.positive_pole, latest.c.value,
               latest.c.n_evidence, latest.c.model_version)
        .join(latest, latest.c.axis_id == Axis.id)
        .where(latest.c.person_id == person_id)
        .order_by(Axis.key)
    )
    with get_session() as session:
        rows = session.execute(stmt).all()
    return [
        ScoreOut(axis=r.key, label=r.label, negative_pole=r.negative_pole, positive_pole=r.positive_pole,
                 value=float(r.value), n_evidence=r.n_evidence, model_version=r.model_version)
        for r in rows
    ]


# first year of each vote-scaling period, by model_version (per Congress, legislature or parliament)
_PERIOD_START = {
    "cacommons-svd": {38: 2004, 39: 2006, 40: 2008, 41: 2011, 42: 2015, 43: 2019, 44: 2021, 45: 2025},
    "bundestag-svd": {67: 2005, 83: 2009, 97: 2013, 111: 2017, 132: 2021, 161: 2025},
    "assemblee-svd": {16: 2022, 17: 2024},
    "ep-svd": {9: 2019, 10: 2024},
    "sejm-svd": {9: 2019, 10: 2023},
}


def _period_start(model_version: str) -> int | None:
    prefix, _, n = model_version.rpartition("-")
    if not n.isdigit():
        return None
    n_ = int(n)
    if prefix in ("voteview-dw-nominate", "voteview-nokken-poole"):
        return 1789 + 2 * (n_ - 1)
    if prefix in ("camara-svd", "senado-svd"):
        return 2023 - 4 * (57 - n_)  # Brazil's 57th legislature began in 2023, one every 4 years
    if prefix in ("ukparl-svd", "riksdag-svd", "tk-svd", "camera-svd", "clcamara-svd", "hcdn-svd", "aureps-svd", "mxdip-svd", "dail-svd", "storting-svd", "ft-svd", "eduskunta-svd", "nr-svd", "psp-svd", "atnr-svd", "ptar-svd", "rada-svd"):  # labelled by start year
        return n_
    return _PERIOD_START.get(prefix, {}).get(n_)


@router.get("/{person_id}/history")
def get_politician_history(person_id: UUID) -> list[dict]:
    """Their compass position year by year, for the profile's time slider.
    x: their vote-based score for the term covering that year. y: that year's
    coded votes (how far from the chamber average, standardized per chamber as
    in today's score) or, for presidents, that year's orders and laws, blended
    with their label like today's score: (n * record + 20 * label) / (n + 20)."""
    with get_session() as session:
        by_start: dict[int, tuple[bool, float]] = {}
        for mv, v, method in session.execute(text(
                f"SELECT model_version, value, method FROM score WHERE person_id = :p "
                f"AND method IN ('votes', 'votes-period') AND axis_id IN {_VOTE_AXES_SQL}"), {"p": person_id}).all():
            start = _period_start(mv)
            # a per-Congress score beats the career-long one for the same Congress
            if start is not None and (start not in by_start or method == "votes-period"):
                by_start[start] = (method == "votes-period", float(v))
        periods = sorted((start, x) for start, (_, x) in by_start.items())
        if not periods:
            return []
        scale = session.execute(text("SELECT data FROM insight WHERE key = 'authority_scale'")).scalar() or {}
        est = session.execute(text(
            "SELECT value FROM score WHERE person_id = :p AND axis_id = :a AND method = 'estimate' ORDER BY computed_at DESC LIMIT 1"),
            {"p": person_id, "a": _AUTHORITY}).scalar()
        evidence = session.execute(text(
            """WITH mine AS MATERIALIZED (
                   SELECT vc.vote_event_id, e.body_id::text grp, extract(year FROM e.date)::int y,
                          CASE vc.option WHEN 'yes' THEN 1.0 ELSE -1.0 END v, tc.authority::float a
                   FROM vote_cast vc JOIN vote_event e ON e.id = vc.vote_event_id
                   JOIN text_coding tc ON tc.text_md5 = md5(coalesce(e.description, e.question))
                   WHERE vc.person_id = :p AND vc.option IN ('yes', 'no') AND tc.authority <> 0),
               floor AS (SELECT vote_event_id, avg(CASE option WHEN 'yes' THEN 1.0 ELSE -1.0 END) m FROM vote_cast
                         WHERE vote_event_id IN (SELECT vote_event_id FROM mine) AND option IN ('yes', 'no') GROUP BY 1),
               votes AS (SELECT y, grp, m.a * (m.v - f.m) x, 1.0 w FROM mine m JOIN floor f USING (vote_event_id)),
               signed AS (
                   SELECT extract(year FROM x.signing_date)::int y, 'president' grp, tc.authority::float x, 1.0 w
                   FROM executive_action x JOIN text_coding tc ON tc.text_md5 = md5(x.title)
                   WHERE x.person_id = :p AND tc.authority <> 0
                   UNION ALL
                   SELECT extract(year FROM b.enacted_date)::int, 'president', tc.authority::float, 0.25 FROM term t
                   JOIN bill b ON b.enacted_date BETWEEN t.start_date AND coalesce(t.end_date, current_date)
                   JOIN text_coding tc ON tc.text_md5 = md5(b.title)
                   WHERE t.person_id = :p AND t.role = 'head_of_state' AND t.start_date IS NOT NULL AND tc.authority <> 0)
               SELECT y, grp, sum(x * w) / sum(w) raw, sum(w) n FROM (SELECT * FROM votes UNION ALL SELECT * FROM signed) u
               GROUP BY y, grp"""), {"p": person_id}).all()

    by_year: dict[int, list] = {}
    for y, grp, raw, n in evidence:
        mean, sd = scale.get(grp, (0.0, 1.0))
        z = max(-1.0, min(1.0, (float(raw) - mean) / (2.5 * sd)))
        by_year.setdefault(y, []).append((z, float(n)))
    out = []
    for year in sorted({y for y, _ in periods} | set(by_year)):
        # the term covering that year; years before their first scored term use the earliest
        xs = [x for start, x in periods if start <= year]
        x = xs[-1] if xs else periods[0][1]
        parts = by_year.get(year, [])
        n = sum(w for _, w in parts)
        record = sum(z * w for z, w in parts) / n if n else None
        if record is not None and est is not None:
            yv = (n * record + 20 * float(est)) / (n + 20)
        elif record is not None and n >= 10:
            yv = record
        else:
            yv = float(est) if est is not None else None
        if yv is not None:
            out.append({"year": year, "x": round(x, 3), "y": round(yv, 3)})
    return out
