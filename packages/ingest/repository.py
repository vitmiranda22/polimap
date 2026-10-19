"""Idempotent upserts from canonical schemas into the Postgres schema.

Entity resolution (ARCHITECTURE.md §7) for Phase 1 is the exact-ID-join case only:
every Phase 1 source (Wikidata, Congress.gov, Voteview) keys off bioguide ID, so a
person is looked up by bioguide first and falls back to creating a new row. Fuzzy
matching is deferred until a source without a bioguide ID is added (Phase 3+).
"""
import unicodedata
import re
import uuid
from datetime import date as date_type

from sqlalchemy import bindparam as sa_bindparam
from sqlalchemy import case, func, select, text
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.orm import Session

from packages.core.models.entities import (
    Bill,
    Body,
    Country,
    Party,
    Person,
    Score,
    Sponsorship,
    Term,
    VoteCast,
    VoteEvent,
)
from packages.core.schemas.canonical import (
    CanonicalBill,
    CanonicalPerson,
    CanonicalVoteEvent,
)

US_HOUSE_ID = uuid.UUID("00000000-0000-0000-0000-000000000002")
US_SENATE_ID = uuid.UUID("00000000-0000-0000-0000-000000000003")
US_EXECUTIVE_ID = uuid.UUID("00000000-0000-0000-0000-000000000004")
BR_CHAMBER_ID = uuid.UUID("00000000-0000-0000-0000-000000000005")
EP_ID = uuid.UUID("00000000-0000-0000-0000-000000000006")
UK_COMMONS_ID = uuid.UUID("00000000-0000-0000-0000-000000000007")
CA_COMMONS_ID = uuid.UUID("00000000-0000-0000-0000-000000000008")
DE_BUNDESTAG_ID = uuid.UUID("00000000-0000-0000-0000-000000000009")
FR_ASSEMBLEE_ID = uuid.UUID("00000000-0000-0000-0000-000000000012")
BR_SENATE_ID = uuid.UUID("00000000-0000-0000-0000-000000000013")
ES_CONGRESO_ID = uuid.UUID("00000000-0000-0000-0000-000000000014")
SE_RIKSDAG_ID = uuid.UUID("00000000-0000-0000-0000-000000000015")
NL_TWEEDE_KAMER_ID = uuid.UUID("00000000-0000-0000-0000-000000000016")
IT_CAMERA_ID = uuid.UUID("00000000-0000-0000-0000-000000000017")
CL_CAMARA_ID = uuid.UUID("00000000-0000-0000-0000-000000000018")
AR_DIPUTADOS_ID = uuid.UUID("00000000-0000-0000-0000-000000000019")
AU_REPS_ID = uuid.UUID("00000000-0000-0000-0000-000000000020")
MX_DIPUTADOS_ID = uuid.UUID("00000000-0000-0000-0000-000000000021")
PL_SEJM_ID = uuid.UUID("00000000-0000-0000-0000-000000000022")
CZ_PSP_ID = uuid.UUID("00000000-0000-0000-0000-000000000023")
NO_STORTING_ID = uuid.UUID("00000000-0000-0000-0000-000000000024")
DK_FOLKETING_ID = uuid.UUID("00000000-0000-0000-0000-000000000025")
FI_EDUSKUNTA_ID = uuid.UUID("00000000-0000-0000-0000-000000000026")
IE_DAIL_ID = uuid.UUID("00000000-0000-0000-0000-000000000027")
CH_NR_ID = uuid.UUID("00000000-0000-0000-0000-000000000028")
AT_NR_ID = uuid.UUID("00000000-0000-0000-0000-000000000029")
PT_AR_ID = uuid.UUID("00000000-0000-0000-0000-000000000030")
UA_RADA_ID = uuid.UUID("00000000-0000-0000-0000-000000000031")
_CHAMBER_BODY = {
    "House": US_HOUSE_ID, "Senate": US_SENATE_ID, "Executive": US_EXECUTIVE_ID, "BR Chamber": BR_CHAMBER_ID, "EU Parliament": EP_ID, "UK Commons": UK_COMMONS_ID, "CA Commons": CA_COMMONS_ID, "DE Bundestag": DE_BUNDESTAG_ID, "FR Assemblee": FR_ASSEMBLEE_ID, "BR Senate": BR_SENATE_ID, "ES Congreso": ES_CONGRESO_ID, "SE Riksdag": SE_RIKSDAG_ID, "NL Tweede Kamer": NL_TWEEDE_KAMER_ID,
    "IT Camera": IT_CAMERA_ID, "CL Camara": CL_CAMARA_ID, "AR Diputados": AR_DIPUTADOS_ID, "AU Reps": AU_REPS_ID, "MX Diputados": MX_DIPUTADOS_ID,
    "PL Sejm": PL_SEJM_ID, "CZ PSP": CZ_PSP_ID, "NO Storting": NO_STORTING_ID, "DK Folketing": DK_FOLKETING_ID, "FI Eduskunta": FI_EDUSKUNTA_ID, "IE Dail": IE_DAIL_ID, "CH Nationalrat": CH_NR_ID, "AT Nationalrat": AT_NR_ID, "PT Assembleia": PT_AR_ID, "UA Rada": UA_RADA_ID,
}


def bulk_upsert_bills(session: Session, bills: list[CanonicalBill]) -> dict[str, uuid.UUID]:
    """Returns {external_id: bill_id}. The same bill arrives from the member's
    sponsored list (has introduced date) and the law list (has law number and
    enacted date), so on conflict fields are merged, never blanked.
    """
    unique = {b.external_id: b for b in bills}  # ON CONFLICT can't touch a row twice in one INSERT
    if not unique:
        return {}
    stmt = insert(Bill).values(
        [
            {
                "id": uuid.uuid4(),
                "body_id": _CHAMBER_BODY[b.chamber],
                "external_id": b.external_id,
                "title": b.title,
                "summary": b.summary,
                "introduced_date": b.introduced_date,
                "enacted_date": b.enacted_date,
                "status": b.status,
                "subjects": b.subjects,
                "full_text_url": b.full_text_url,
                "source_ids": b.source_ids,
            }
            for b in unique.values()
        ]
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[Bill.body_id, Bill.external_id],
        set_={
            "title": stmt.excluded.title,
            "status": func.coalesce(stmt.excluded.status, Bill.status),
            "introduced_date": func.coalesce(stmt.excluded.introduced_date, Bill.introduced_date),
            "enacted_date": func.coalesce(stmt.excluded.enacted_date, Bill.enacted_date),
            "subjects": case(
                (func.cardinality(stmt.excluded.subjects) > 0, stmt.excluded.subjects), else_=Bill.subjects
            ),
            "full_text_url": func.coalesce(stmt.excluded.full_text_url, Bill.full_text_url),
            "source_ids": Bill.source_ids.op("||")(stmt.excluded.source_ids),
        },
    ).returning(Bill.external_id, Bill.id)
    return dict(session.execute(stmt).all())


def bulk_insert_sponsorships(session: Session, rows: list[dict]) -> None:
    """rows: [{bill_id, person_id, kind}]; existing links are left alone."""
    if rows:
        session.execute(insert(Sponsorship).values(rows).on_conflict_do_nothing())


def bulk_upsert_vote_events(
    session: Session, events: list[CanonicalVoteEvent], source: str = "voteview"
) -> dict[str, uuid.UUID]:
    """Returns {external_id: vote_event_id}, keyed by source_ids[source]
    ("voteview", "camara"). One lookup for the batch, then bulk update/insert;
    full history is 100k+ roll calls, too many for a query per roll call. The
    bill number lives in source_ids (bills from other Congresses aren't loaded,
    so bill_id can't always be resolved).
    """
    if not events:
        return {}
    source_id = VoteEvent.source_ids[source].astext
    existing = dict(
        session.execute(
            select(source_id, VoteEvent.id).where(source_id.in_([e.external_id for e in events]))
        ).all()
    )
    rows = [
        {
            "body_id": _CHAMBER_BODY[e.chamber],
            "date": e.date,
            "question": e.question,
            "description": e.description,
            "result": e.result,
            "source_ids": {source: e.external_id, "bill_number": e.bill_external_id}
            if e.bill_external_id
            else {source: e.external_id},
        }
        for e in events
    ]
    updates = [{**r, "_event_id": existing[e.external_id]} for r, e in zip(rows, events) if e.external_id in existing]
    inserts = [r for r, e in zip(rows, events) if e.external_id not in existing]
    if updates:
        session.execute(VoteEvent.__table__.update().where(VoteEvent.id == sa_bindparam("_event_id")), updates)
    for start in range(0, len(inserts), 1000):
        stmt = insert(VoteEvent).values(inserts[start : start + 1000]).returning(source_id, VoteEvent.id)
        existing.update(dict(session.execute(stmt).all()))
    return existing


def bulk_upsert_vote_casts(
    session: Session, rows: list[dict[str, uuid.UUID | str]]
) -> None:
    """Single round-trip for many rows (Voteview volume is 10^5+ rows per
    Congress, too many for one statement per row). Absences aren't stored:
    they place no one and were 11% of 61M rows.
    """
    rows = [r for r in rows if r["option"] != "absent"]
    if not rows:
        return
    stmt = insert(VoteCast).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=[VoteCast.vote_event_id, VoteCast.person_id],
        set_={"option": stmt.excluded.option},
    )
    session.execute(stmt)


def current_president_id(session: Session) -> uuid.UUID | None:
    """Voteview's President row has no bioguide ID; resolve it to whoever holds
    an open-ended head_of_state term.
    shortcut: right for the current Congress only; past Congresses need the
    president whose term overlaps that Congress's dates.
    """
    return session.execute(
        select(Term.person_id).where(
            Term.body_id == US_EXECUTIVE_ID, Term.role == "head_of_state", Term.end_date.is_(None)
        )
    ).scalar()


def score_series(model_version: str | None) -> str:
    """'wikidata-estimate-2026-10' -> 'wikidata-estimate': monthly runs of one method are one series
    ('camara-svd-57', a legislature, stays as it is)."""
    return re.sub(r"-\d{4}-\d{2}$", "", model_version or "")


SERIES_SQL = r"regexp_replace(model_version, '-\d{4}-\d{2}$', '')"


def insert_scores(session: Session, rows: list[dict]) -> None:
    """Append-only (ARCHITECTURE.md §5): each scoring run adds rows, never updates.
    A row equal to that series' latest value isn't added: monthly reruns repeated
    unchanged values (43% of the table), and the earlier row already says it."""
    if not rows:
        return
    latest = {
        (r.person_id, r.axis_id, r.method, r.series): r.value
        for r in session.execute(text(
            f"""SELECT DISTINCT ON (person_id, axis_id, method, {SERIES_SQL}) person_id, axis_id, method, {SERIES_SQL} AS series, value
                FROM score WHERE person_id = ANY(:p) ORDER BY person_id, axis_id, method, {SERIES_SQL}, computed_at DESC"""),
            {"p": list({r["person_id"] for r in rows})})
    }
    rows = [r for r in rows
            if (prev := latest.get((r["person_id"], r["axis_id"], r["method"], score_series(r.get("model_version"))))) is None
            or abs(prev - r["value"]) > 1e-9]
    if rows:
        session.execute(insert(Score), rows)


def upsert_wikidata_parties(session: Session, parties: dict[str, dict], country_id: uuid.UUID) -> dict[str, uuid.UUID]:
    """{qid: party_id}. A party is filed under the country of the first
    politician seen in it (Wikidata's own P17 is often missing)."""
    if not parties:
        return {}
    rows = [
        {"id": uuid.uuid4(), "country_id": country_id, "wikidata_qid": qid, "name": p["name"], "short_name": p["short_name"],
         "position": p["left_right"], "authority": p["authority"], "position_basis": p["basis"]}
        for qid, p in parties.items()
    ]
    stmt = insert(Party).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=["wikidata_qid"],
        index_where=Party.wikidata_qid.isnot(None),
        set_={c: stmt.excluded[c] for c in ("name", "short_name", "position", "authority", "position_basis")},
    ).returning(Party.wikidata_qid, Party.id)
    return dict(session.execute(stmt).all())


def set_person_affiliations(session: Session, rows: list[tuple[str, uuid.UUID | None, str | None]]) -> None:
    """rows: (person wikidata qid, party_id, office)"""
    for start in range(0, len(rows), 5000):
        qids, parties, offices = zip(*rows[start : start + 5000])
        session.execute(
            text(
                "UPDATE person p SET party_id = v.party, office = v.office "
                "FROM unnest(CAST(:q AS text[]), CAST(:p AS uuid[]), CAST(:o AS text[])) AS v(qid, party, office) "
                "WHERE p.wikidata_qid = v.qid"
            ),
            {"q": list(qids), "p": list(parties), "o": list(offices)},
        )


def refine_party_positions_from_votes(session: Session, party_ids: list[uuid.UUID], vote_axes: list[uuid.UUID]) -> int:
    """Left/right of a party = mean of its members' vote-based placements when
    at least 5 members have one: what they do beats what the party is labelled."""
    if not party_ids:
        return 0
    return session.execute(
        text(
            """UPDATE party pa SET position = m.avg, position_basis = 'votes of ' || m.n || ' members'
            FROM (SELECT pe.party_id, avg(s.v) AS avg, count(*) AS n
                  FROM person pe
                  JOIN (SELECT person_id, avg(value) AS v FROM score WHERE axis_id = ANY(:axes) GROUP BY person_id) s
                    ON s.person_id = pe.id
                  WHERE pe.party_id = ANY(:parties)
                  GROUP BY pe.party_id HAVING count(*) >= 5) m
            WHERE pa.id = m.party_id"""
        ),
        {"axes": vote_axes, "parties": party_ids},
    ).rowcount


def all_person_ids_by_bioguide(session: Session) -> dict[str, uuid.UUID]:
    bioguide = Person.source_ids["bioguide"].astext
    rows = session.execute(select(Person.id, bioguide.label("bioguide")).where(bioguide.isnot(None))).all()
    return {r.bioguide: r.id for r in rows}


def bulk_upsert_persons(
    session: Session, people: list[CanonicalPerson], country_id: uuid.UUID | None = None
) -> dict[str, uuid.UUID]:
    """Returns {wikidata_qid: person_id}. Single round trip for the whole batch;
    loads go through here (10^4-10^5 rows).

    Several sources write the same person (Congress import, worldwide import), so
    on conflict values are merged, never blanked: source_ids are combined (keeps
    the bioguide ID votes resolve through), a missing photo/birth date keeps the
    stored one, and the first country assigned is kept (dual citizens).
    """
    if not people:
        return {}
    stmt = insert(Person).values(
        [
            {
                "full_name": p.full_name,
                "wikidata_qid": p.wikidata_qid,
                "birth_date": p.birth_date,
                "photo_url": p.photo_url,
                "source_ids": p.source_ids,
                "country_id": country_id,
            }
            for p in people
        ]
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[Person.wikidata_qid],
        set_={
            "full_name": stmt.excluded.full_name,
            "birth_date": func.coalesce(stmt.excluded.birth_date, Person.birth_date),
            "photo_url": func.coalesce(stmt.excluded.photo_url, Person.photo_url),
            "source_ids": Person.source_ids.op("||")(stmt.excluded.source_ids),
            "country_id": func.coalesce(Person.country_id, stmt.excluded.country_id),
        },
    ).returning(Person.wikidata_qid, Person.id)
    rows = session.execute(stmt).all()
    return {r.wikidata_qid: r.id for r in rows}


def upsert_bodies(session: Session, names: set[str], country_id: uuid.UUID, level: str) -> dict[str, uuid.UUID]:
    """Returns {name: body_id}, creating missing bodies (e.g. "California Senate")."""
    existing = dict(
        session.execute(select(Body.name, Body.id).where(Body.name.in_(names), Body.country_id == country_id)).all()
    )
    missing = names - existing.keys()
    if missing:
        stmt = insert(Body).values(
            [{"id": uuid.uuid4(), "name": n, "country_id": country_id, "level": level} for n in missing]
        ).returning(Body.name, Body.id)
        existing.update(dict(session.execute(stmt).all()))
    return existing


def _name_key(name: str) -> str:
    """Case- and accent-insensitive: "José Silva" and "JOSE SILVA" match."""
    return "".join(c for c in unicodedata.normalize("NFKD", name.casefold()) if not unicodedata.combining(c)).strip()


def _dates_agree(a: object, b: object) -> bool:
    """Equal, or the same date written two ways: day and month swapped
    (1912-07-12 vs 1912-12-07), or a year-only date stored as Jan 1 in the same year."""
    if a == b:
        return True
    if not (isinstance(a, date_type) and isinstance(b, date_type)) or a.year != b.year:
        return False
    swapped = (a.month, a.day) == (b.day, b.month)
    year_only = (a.month, a.day) == (1, 1) or (b.month, b.day) == (1, 1)
    return swapped or year_only


def _match_by_name(
    candidates: list[tuple[uuid.UUID, object]], birth_date: object, allow_missing_date: bool = True
) -> uuid.UUID | None:
    """Same name and same birth date matches. Weaker evidence (dates written
    differently, or a missing date when allow_missing_date) counts only if
    exactly one person in the country has that name, so common names never
    merge on a guess. Clearly different birth dates never match.
    """
    if birth_date is not None:
        same = [pid for pid, dob in candidates if dob == birth_date]
        if same:
            return same[0]
    if len(candidates) != 1:
        return None
    pid, dob = candidates[0]
    if dob is None or birth_date is None:
        return pid if allow_missing_date else None
    return pid if _dates_agree(dob, birth_date) else None


def merge_people(session: Session, duplicate_id: uuid.UUID, target_id: uuid.UUID) -> None:
    """Folds one person record into another: everything that points at the
    duplicate moves to the target (a vote both records cast on the same roll
    call keeps the target's), IDs and missing fields are combined, and the
    duplicate is deleted.
    """
    p = {"dup": duplicate_id, "target": target_id}
    session.execute(text(
        "DELETE FROM vote_cast d USING vote_cast t WHERE d.person_id = :dup AND t.person_id = :target "
        "AND t.vote_event_id = d.vote_event_id"
    ), p)
    session.execute(text(
        "DELETE FROM sponsorship d USING sponsorship t WHERE d.person_id = :dup AND t.person_id = :target "
        "AND t.bill_id = d.bill_id AND t.kind = d.kind"
    ), p)
    session.execute(text(
        "DELETE FROM endorsement d USING endorsement t WHERE d.person_id = :dup AND t.person_id = :target "
        "AND t.ballot_measure_id = d.ballot_measure_id"
    ), p)
    for table in ("vote_cast", "sponsorship", "endorsement", "term", "score", "stance", "statement", "executive_action", "report", "suggestion"):
        session.execute(text(f"UPDATE {table} SET person_id = :target WHERE person_id = :dup"), p)
    session.execute(text(
        "UPDATE person t SET source_ids = d.source_ids || t.source_ids, "
        "photo_url = coalesce(t.photo_url, d.photo_url), birth_date = coalesce(t.birth_date, d.birth_date), "
        "country_id = coalesce(t.country_id, d.country_id) FROM person d WHERE t.id = :target AND d.id = :dup"
    ), p)
    session.execute(text("DELETE FROM person WHERE id = :dup"), p)


def bulk_upsert_people_by_source(
    session: Session, people: list[dict], country_id: uuid.UUID, source: str
) -> dict[str, uuid.UUID]:
    """Returns {source_id: person_id} for people from a source without Wikidata
    IDs (source "openstates", "camara"; each dict has source_id, full_name,
    birth_date, photo_url, optional alt_names). Matched by that source's ID
    (reruns), else by name (or an alt name) + birth date among the country's
    people, ignoring case and accents (ARCHITECTURE.md §7 fallback; e.g. a
    deputy already loaded from Wikidata), else inserted.
    """
    src_id = Person.source_ids[source].astext
    by_src = dict(
        session.execute(select(src_id, Person.id).where(src_id.in_([p["source_id"] for p in people]))).all()
    )
    by_name: dict[str, list[tuple[uuid.UUID, object]]] = {}
    for r in session.execute(
        select(Person.full_name, Person.birth_date, Person.id).where(
            Person.country_id == country_id, Person.source_ids[source].astext.is_(None)
        )
    ).all():
        by_name.setdefault(_name_key(r.full_name), []).append((r.id, r.birth_date))

    result: dict[str, uuid.UUID] = {}
    updates, inserts = [], []
    for p in people:
        person_id = by_src.get(p["source_id"])
        if person_id is None:
            for name in [p["full_name"], *p.get("alt_names", [])]:
                # US names collide too often to merge on a name alone; Brazilian
                # deputies' full names are distinctive enough
                person_id = _match_by_name(by_name.get(_name_key(name), []), p["birth_date"], source != "openstates")
                if person_id:
                    break
        if person_id is not None:
            result[p["source_id"]] = person_id
            updates.append({"_person_id": person_id, "_src": {source: p["source_id"]}, "_photo": p["photo_url"]})
        else:
            inserts.append(p)

    if updates:
        session.execute(
            Person.__table__.update()
            .where(Person.id == sa_bindparam("_person_id"))
            .values(
                source_ids=Person.source_ids.op("||")(sa_bindparam("_src", type_=JSONB)),
                photo_url=func.coalesce(sa_bindparam("_photo"), Person.photo_url),
            ),
            updates,
        )
    for start in range(0, len(inserts), 1000):
        chunk = inserts[start : start + 1000]
        stmt = insert(Person).values(
            [
                {
                    "id": uuid.uuid4(),
                    "full_name": p["full_name"],
                    "birth_date": p["birth_date"],
                    "photo_url": p["photo_url"],
                    "source_ids": {source: p["source_id"]},
                    "country_id": country_id,
                }
                for p in chunk
            ]
        ).returning(src_id, Person.id)
        result.update(dict(session.execute(stmt).all()))
    return result


def upsert_countries(session: Session, countries: list[tuple[str, str]]) -> dict[str, uuid.UUID]:
    """countries: [(iso2, name)]. Returns {iso2: country_id}; existing rows
    (e.g. the seeded US row other tables reference) are kept as-is.
    """
    if countries:
        session.execute(
            insert(Country)
            .values([{"id": uuid.uuid4(), "iso2": iso, "name": name} for iso, name in countries])
            .on_conflict_do_nothing(index_elements=[Country.iso2])
        )
    return {r.iso2: r.id for r in session.execute(select(Country.iso2, Country.id)).all()}


def bulk_upsert_parties(
    session: Session, names: set[str], country_id: uuid.UUID
) -> dict[str, uuid.UUID]:
    """Returns {name: party_id}, creating any party rows that don't exist yet."""
    if not names:
        return {}
    existing = session.execute(
        select(Party.name, Party.id).where(
            Party.name.in_(names), Party.country_id == country_id
        )
    ).all()
    result = {r.name: r.id for r in existing}

    missing = names - result.keys()
    if missing:
        stmt = (
            insert(Party)
            .values([{"name": name, "country_id": country_id} for name in missing])
            .on_conflict_do_nothing()
            .returning(Party.name, Party.id)
        )
        for r in session.execute(stmt).all():
            result[r.name] = r.id
    return result


def bulk_upsert_terms(session: Session, rows: list[dict]) -> None:
    """rows: [{person_id, chamber, party_id, start_date, end_date}, ...].
    Keyed on (person_id, body_id, start_date): Wikidata has no stable per-term
    ID, so two terms with an unknown start_date for one person merge. There is no
    DB-level unique constraint for this (start_date is nullable and NULLs never
    conflict in Postgres), so existing (person_id, body_id, start_date) keys
    are fetched once up front and used to split the batch into updates vs.
    inserts, keeping this idempotent across repeated ingestion runs.
    """
    if not rows:
        return

    person_ids = {r["person_id"] for r in rows}
    existing = session.execute(
        select(Term.id, Term.person_id, Term.body_id, Term.start_date).where(
            Term.person_id.in_(person_ids)
        )
    ).all()
    existing_by_key = {(e.person_id, e.body_id, e.start_date): e.id for e in existing}

    seen_in_batch: dict[tuple, dict] = {}
    for r in rows:
        body_id = r.get("body_id") or _CHAMBER_BODY[r["chamber"]]
        key = (r["person_id"], body_id, r["start_date"])
        # last write wins for duplicate keys within the same batch (Wikidata can
        # return the same person/position pair more than once in one query)
        seen_in_batch[key] = {
            "person_id": r["person_id"],
            "body_id": body_id,
            "party_id": r["party_id"],
            "district": r.get("district"),
            "start_date": r["start_date"],
            "end_date": r["end_date"],
            "role": r.get("role", "member"),
        }

    to_insert = []
    to_update = []
    for key, values in seen_in_batch.items():
        term_id = existing_by_key.get(key)
        if term_id is not None:
            to_update.append({**values, "_term_id": term_id})
        else:
            to_insert.append(values)

    if to_insert:
        session.execute(insert(Term), to_insert)
    if to_update:
        session.execute(
            Term.__table__.update().where(Term.id == sa_bindparam("_term_id")), to_update
        )
