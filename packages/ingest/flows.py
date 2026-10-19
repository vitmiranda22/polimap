"""Phase 1 ingestion: Wikidata (people/parties) then Voteview (votes), in that
order, since vote_cast rows resolve against person rows that must already exist.
Congress.gov (bills/sponsors) is wired the same way once CONGRESS_GOV_API_KEY is set.
"""
import subprocess
import json
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
from sqlalchemy import func, select, text, update

from packages.core.db import get_session, settings
from packages.core.schemas.canonical import (
    CanonicalBill,
    CanonicalParty,
    CanonicalPerson,
    CanonicalTerm,
    CanonicalVoteCast,
    CanonicalVoteEvent,
)
from packages.ingest.connectors import ar_diputados, at_nationalrat, au_reps, br_bills, br_camara, br_senado, br_tse, ca_commons, ch_nationalrat, cl_camara, cz_psp, de_bundestag, dk_folketing, es_congreso, eu_parliament, fi_eduskunta, ie_dail, fi_kuntavaalit, fr_assemblee, fr_municipales, it_camera, mx_diputados, nl_tweede_kamer, no_storting, pl_sejm, pt_assembleia, se_riksdag, uk_commons, us_federal_register, us_openstates, wikipedia_bios, wikidata_affiliations, wikidata_lookup, wikidata_world
from packages.ingest.connectors.us_congress import FIRST_CONGRESS_COVERED, USCongressConnector
from packages.ingest.connectors.us_voteview import CURRENT_CONGRESS, USVoteviewConnector
from packages.ingest.connectors.wikidata import WikidataConnector
from packages.core.models.entities import Party, Person, Score, Term, VoteCast, VoteEvent
from packages.scoring import bio_coding
from packages.scoring.votes import coding
from packages.scoring.votes.ideal_points import estimate, orient
from packages.ingest.repository import (
    BR_CHAMBER_ID,
    UK_COMMONS_ID,
    CA_COMMONS_ID,
    DE_BUNDESTAG_ID,
    FR_ASSEMBLEE_ID,
    BR_SENATE_ID,
    ES_CONGRESO_ID,
    SE_RIKSDAG_ID,
    NL_TWEEDE_KAMER_ID,
    IT_CAMERA_ID,
    CL_CAMARA_ID,
    AR_DIPUTADOS_ID,
    AU_REPS_ID,
    MX_DIPUTADOS_ID,
    PL_SEJM_ID,
    CZ_PSP_ID,
    NO_STORTING_ID,
    DK_FOLKETING_ID,
    FI_EDUSKUNTA_ID,
    IE_DAIL_ID,
    CH_NR_ID,
    AT_NR_ID,
    PT_AR_ID,
    UA_RADA_ID,
    US_EXECUTIVE_ID,
    EP_ID,
    _match_by_name,
    _name_key,
    merge_people,
    all_person_ids_by_bioguide,
    refine_party_positions_from_votes,
    set_person_affiliations,
    upsert_wikidata_parties,
    bulk_insert_sponsorships,
    bulk_upsert_bills,
    bulk_upsert_parties,
    bulk_upsert_persons,
    bulk_upsert_terms,
    bulk_upsert_vote_casts,
    bulk_upsert_people_by_source,
    bulk_upsert_vote_events,
    current_president_id,
    insert_scores,
    upsert_bodies,
    upsert_countries,
)

US_COUNTRY_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
NOMINATE_DIM1 = uuid.UUID("00000000-0000-0000-0000-000000000101")
NOMINATE_DIM2 = uuid.UUID("00000000-0000-0000-0000-000000000102")


def run_wikidata() -> int:
    """Bulk-oriented: the full historical pull is ~35k rows, too many for
    one-statement-per-row upserts (see run_voteview's docstring for the same
    issue at larger scale). Normalizes everything in memory first, then writes
    persons, parties and terms in three passes since terms need their IDs.
    """
    connector = WikidataConnector()
    people: list[CanonicalPerson] = []
    party_names: set[str] = set()
    # one list entry per (person, term) row; party_name resolved to party_id after
    term_rows: list[dict] = []

    for raw in connector.fetch():
        entities = connector.normalize(raw)
        person = next(e for e in entities if isinstance(e, CanonicalPerson))
        people.append(person)

        term = next((e for e in entities if isinstance(e, CanonicalTerm)), None)
        party = next((e for e in entities if isinstance(e, CanonicalParty)), None)
        if party is not None:
            party_names.add(party.name)
        if term is not None:
            term_rows.append(
                {
                    "person_wikidata_qid": person.wikidata_qid,
                    "chamber": term.chamber,
                    "role": term.role,
                    "party_name": term.party_name,
                    "start_date": term.start_date,
                    "end_date": term.end_date,
                }
            )

    print(f"  wikidata: fetched {len(people)} rows, normalizing...")

    # dedupe by QID: a person can appear multiple times (multiple terms, or
    # Wikidata query duplicates); ON CONFLICT DO UPDATE errors if the same key
    # appears twice in one INSERT's VALUES list. source_ids are merged so a
    # senator-turned-president keeps the bioguide ID from the Congress query.
    by_qid: dict[str, CanonicalPerson] = {}
    for p in people:
        if p.wikidata_qid in by_qid:
            p.source_ids = {**by_qid[p.wikidata_qid].source_ids, **p.source_ids}
        by_qid[p.wikidata_qid] = p
    unique_people = list(by_qid.values())

    _CHUNK = 1000
    with get_session() as session:
        qid_to_person_id: dict[str, uuid.UUID] = {}
        for i in range(0, len(unique_people), _CHUNK):
            chunk = unique_people[i : i + _CHUNK]
            qid_to_person_id.update(bulk_upsert_persons(session, chunk, US_COUNTRY_ID))
            session.commit()
        print(f"  wikidata: {len(qid_to_person_id)} persons written")

        name_to_party_id = bulk_upsert_parties(session, party_names, US_COUNTRY_ID)
        session.commit()
        print(f"  wikidata: {len(name_to_party_id)} parties written")

        resolved_terms = [
            {
                "person_id": qid_to_person_id[t["person_wikidata_qid"]],
                "chamber": t["chamber"],
                "role": t["role"],
                "party_id": name_to_party_id.get(t["party_name"]) if t["party_name"] else None,
                "start_date": t["start_date"],
                "end_date": t["end_date"],
            }
            for t in term_rows
            if t["person_wikidata_qid"] in qid_to_person_id
        ]
        for i in range(0, len(resolved_terms), _CHUNK):
            bulk_upsert_terms(session, resolved_terms[i : i + _CHUNK])
            session.commit()
        print(f"  wikidata: {len(resolved_terms)} terms written")

    return len(people)


_VOTE_CAST_BATCH = 5000


def run_voteview(chamber: str, congress: int = CURRENT_CONGRESS) -> dict[str, int]:
    """Bulk-oriented: Voteview-scale volume (10^5+ rows per Congress) makes a
    per-row round trip to Supabase prohibitively slow, so people are resolved
    once up front, roll calls are written in one batch, and vote_cast rows are
    flushed in large single-statement batches.
    """
    connector = USVoteviewConnector(congress=congress, chamber=chamber)
    events: dict[str, CanonicalVoteEvent] = {}
    casts: list[CanonicalVoteCast] = []
    for raw in connector.fetch():
        event, cast = connector.normalize(raw)
        events[event.external_id] = event
        casts.append(cast)

    resolved = unresolved = 0
    with get_session() as session:
        bioguide_to_person_id = all_person_ids_by_bioguide(session)
        president_id = current_president_id(session) if congress == CURRENT_CONGRESS else None
        event_ids = bulk_upsert_vote_events(session, list(events.values()))
        session.commit()

        pending: list[dict] = []
        for cast in casts:
            person_id = president_id if cast.president else bioguide_to_person_id.get(cast.person_bioguide_id or "")
            if person_id is None:
                unresolved += 1
                continue
            pending.append(
                {"vote_event_id": event_ids[cast.vote_event_external_id], "person_id": person_id, "option": cast.option}
            )
            resolved += 1
            if len(pending) >= _VOTE_CAST_BATCH:
                bulk_upsert_vote_casts(session, pending)
                session.commit()
                pending = []
        bulk_upsert_vote_casts(session, pending)
        session.commit()
    return {"resolved": resolved, "unresolved": unresolved, "roll_calls": len(events)}


def run_scores(congress: int = CURRENT_CONGRESS) -> int:
    """Appends each member's DW-NOMINATE placement (Voteview) to the score
    history. Evidence is the member's roll-call votes; n_evidence is how many
    votes Voteview scored them on.
    """
    with get_session() as session:
        bioguide_to_person_id = all_person_ids_by_bioguide(session)
        president_id = current_president_id(session) if congress == CURRENT_CONGRESS else None
        now = datetime.now(timezone.utc)
        rows: dict[tuple, dict] = {}
        for chamber in ("House", "Senate"):
            for m in USVoteviewConnector(congress=congress, chamber=chamber).fetch_members():
                person_id = president_id if m["chamber"] == "President" else bioguide_to_person_id.get(m["bioguide_id"])
                if person_id is None:
                    continue
                for axis_id, column in ((NOMINATE_DIM1, "nominate_dim1"), (NOMINATE_DIM2, "nominate_dim2")):
                    if not m[column]:
                        continue
                    # the President appears in both chambers' files; keep one row
                    rows[(person_id, axis_id)] = {
                        "person_id": person_id,
                        "axis_id": axis_id,
                        "method": "votes",
                        "value": float(m[column]),
                        "n_evidence": int(float(m["nominate_number_of_votes"] or 0)) or None,
                        "computed_at": now,
                        "model_version": f"voteview-dw-nominate-{congress}",
                    }
        insert_scores(session, list(rows.values()))
        session.commit()
    return len(rows)


def run_scores_history() -> int:
    """DW-NOMINATE for everyone who ever served (Voteview's per-Congress member
    files), taken from each member's most recent Congress; that Congress goes in
    model_version so the chart compares them with their own contemporaries.
    Current members are left to run_scores.
    shortcut: past presidents have no bioguide ID and are skipped.
    """
    latest: dict[str, dict] = {}
    # newest first (including the current Congress, so current members are seen
    # and skipped below), so the first row seen for a member is their latest
    for congress in range(CURRENT_CONGRESS, 0, -1):
        for chamber in ("House", "Senate"):
            for m in USVoteviewConnector(congress=congress, chamber=chamber).fetch_members():
                if m["bioguide_id"] and m["nominate_dim1"] and m["bioguide_id"] not in latest:
                    latest[m["bioguide_id"]] = m
    with get_session() as session:
        bioguide_to_person_id = all_person_ids_by_bioguide(session)
        now = datetime.now(timezone.utc)
        rows = []
        for bioguide, m in latest.items():
            person_id = bioguide_to_person_id.get(bioguide)
            if person_id is None or int(m["congress"]) == CURRENT_CONGRESS:
                continue
            for axis_id, column in ((NOMINATE_DIM1, "nominate_dim1"), (NOMINATE_DIM2, "nominate_dim2")):
                if m[column]:
                    rows.append({
                        "person_id": person_id,
                        "axis_id": axis_id,
                        "method": "votes",
                        "value": float(m[column]),
                        "n_evidence": int(float(m["nominate_number_of_votes"] or 0)) or None,
                        "computed_at": now,
                        "model_version": f"voteview-dw-nominate-{int(m['congress'])}",
                    })
        for start in range(0, len(rows), 5000):
            insert_scores(session, rows[start : start + 5000])
        session.commit()
    return len(rows)


def run_vote_history() -> None:
    """Every past Congress's roll calls, newest first, until the free-tier guard.
    Resumable: chamber-Congresses listed in history_import_done.txt are skipped
    (written only after all of that Congress's votes are committed, so a run
    stopped mid-way redoes the partial one).
    """
    done = set(_HISTORY_DONE.read_text().split()) if _HISTORY_DONE.exists() else set()
    for congress in range(CURRENT_CONGRESS - 1, 0, -1):
        for chamber, code in (("House", "H"), ("Senate", "S")):
            if f"{code}{congress}" in done:
                continue
            with get_session() as session:
                size = session.execute(text("SELECT pg_database_size(current_database())")).scalar_one()
            # one House Congress adds ~60-80 MB, so leave room for a whole step
            if size + _HISTORY_STEP_HEADROOM > _DB_SIZE_LIMIT:
                print(f"history: STOPPED at {size // 2**20} MB before {chamber} {congress} (free-tier guard)")
                return
            stats = run_voteview(chamber, congress)
            if stats["roll_calls"] == 0 or stats["resolved"] == 0:
                # every Congress has roll calls; nothing joined means a parsing bug, not "done"
                print(f"history: WARNING {chamber} {congress} imported nothing, not marked done")
                continue
            with _HISTORY_DONE.open("a") as f:
                f.write(f"{code}{congress}\n")
            print(f"history: {chamber} {congress}: {stats['roll_calls']} roll calls, "
                  f"{stats['resolved']} votes ({size // 2**20} MB)")


# stop before Supabase's 500 MB free tier (read-only above); DB_SIZE_LIMIT_MB=0 lifts it locally
_DB_SIZE_LIMIT = (settings.db_size_limit_mb or 10**9) * 1024 * 1024
_HISTORY_STEP_HEADROOM = 100 * 1024 * 1024
# shortcut: progress kept in a local file so a rerun skips finished countries;
# move to the ingest_run table (ARCHITECTURE.md §11) once it exists.
_WORLD_DONE = Path(__file__).resolve().parents[2] / "world_import_done.txt"
_HISTORY_DONE = Path(__file__).resolve().parents[2] / "history_import_done.txt"
_BR_DONE = Path(__file__).resolve().parents[2] / "br_import_done.txt"


def run_world() -> None:
    """Every politician on Wikidata, one country at a time.
    Resumable: countries listed in world_import_done.txt are skipped.
    """
    done = set(_WORLD_DONE.read_text().split()) if _WORLD_DONE.exists() else set()
    countries = [c for c in wikidata_world.fetch_countries() if c["iso2"] not in done]
    print(f"world: {len(countries)} countries to go ({len(done)} already done)")

    with get_session() as session:
        iso_to_id = upsert_countries(session, [(c["iso2"], c["name"]) for c in countries])
        session.commit()

        total = 0
        for i, country in enumerate(countries, 1):
            size = session.execute(text("SELECT pg_database_size(current_database())")).scalar_one()
            if size > _DB_SIZE_LIMIT:
                print(f"world: STOPPED at {size // 2**20} MB before {country['name']} (free-tier guard)")
                return

            expected = wikidata_world.count_people(country["qid"])
            people, returned = wikidata_world.fetch_people(country["qid"], expected) if expected else ([], 0)
            if returned != expected:
                print(f"world: SKIPPED {country['name']}: got {returned} of {expected} people (short read)")
                continue

            for start in range(0, len(people), 1000):
                bulk_upsert_persons(session, people[start : start + 1000], iso_to_id[country["iso2"]])
                session.commit()
            with _WORLD_DONE.open("a") as f:
                f.write(country["iso2"] + "\n")
            total += len(people)
            print(f"world: [{i}/{len(countries)}] {country['name']}: {len(people)} ({total} total, {size // 2**20} MB)")


def run_bills() -> dict[str, int]:
    """Every law since 1973 (Congress.gov), then every bill sponsored by each
    member who voted since then, linked to its sponsor. Members come from the
    loaded roll calls, so rerun after the vote history grows to cover more.
    """
    connector = USCongressConnector()
    laws = 0
    with get_session() as session:
        # resumable: skip Congresses whose laws are loaded and members already linked
        loaded = {
            int(r[0])
            for r in session.execute(
                text("SELECT DISTINCT split_part(external_id, '-', 2) FROM bill WHERE enacted_date IS NOT NULL")
            ).all()
        }
        linked = {r[0] for r in session.execute(text("SELECT DISTINCT person_id FROM sponsorship")).all()}
        for congress in range(FIRST_CONGRESS_COVERED, CURRENT_CONGRESS + 1):
            if congress in loaded and congress != CURRENT_CONGRESS:  # the current one keeps gaining laws
                continue
            bills = [b for raw in connector.fetch_laws(congress) for b in connector.normalize(raw)]
            bulk_upsert_bills(session, bills)  # type: ignore[arg-type]
            session.commit()
            laws += len(bills)
            print(f"  laws: {congress}th Congress done ({laws} so far)")

        # Members who actually voted since 1973 (Congress.gov's coverage), most
        # recent first. Not "open-ended term": thousands of historical members
        # have no end date in Wikidata and Congress.gov 404s on them.
        members = session.execute(
            text(
                "SELECT p.id, p.source_ids->>'bioguide' FROM person p "
                "JOIN vote_cast vc ON vc.person_id = p.id JOIN vote_event e ON e.id = vc.vote_event_id "
                "WHERE p.source_ids ? 'bioguide' AND e.date >= DATE '1973-01-03' "
                "GROUP BY p.id ORDER BY max(e.date) DESC"
            )
        ).all()
        def fetch(bioguide: str) -> list | None:
            try:
                # amendments come back in the same list without a bill type
                return [raw for raw in connector.fetch_member_sponsored(bioguide) if raw.get("type")]
            except httpx.HTTPStatusError as e:
                if e.response.status_code != 404:
                    raise
                return None

        # Congress.gov takes ~7s per page, so pages are fetched 8 members at a
        # time (well under the 20k requests/hour key limit); writes stay serial.
        todo = [(pid, bg) for pid, bg in members if pid not in linked]
        sponsored = 0
        with ThreadPoolExecutor(max_workers=8) as pool:
            futures = {pool.submit(fetch, bg): (pid, bg) for pid, bg in todo}
            for future in as_completed(futures):
                person_id, bioguide = futures[future]
                raws = future.result()
                if raws is None:
                    print(f"  sponsored: {bioguide} not on Congress.gov yet, skipped")
                    continue
                bills = [b for raw in raws for b in connector.normalize(raw)]
                bill_ids = bulk_upsert_bills(session, bills)  # type: ignore[arg-type]
                bulk_insert_sponsorships(
                    session, [{"bill_id": bid, "person_id": person_id, "kind": "sponsor"} for bid in bill_ids.values()]
                )
                session.commit()
                sponsored += len(bill_ids)
                print(f"  sponsored: {bioguide} {len(bill_ids)} ({sponsored} so far)")
    return {"laws": laws, "members": len(members), "sponsored_bills": sponsored}


def run_brazil() -> dict[str, int]:
    """Brazil's Chamber of Deputies: every deputy, and every plenary vote since
    2003, with a term per legislature (party and state as they voted).
    Wikidata's Brazilians are loaded first so deputies merge with them by name
    + birth date instead of being duplicated.
    Resumable: years in br_import_done.txt are skipped (the current year always reruns).
    """
    done_countries = set(_WORLD_DONE.read_text().split()) if _WORLD_DONE.exists() else set()
    with get_session() as session:
        br_id = session.execute(text("SELECT id FROM country WHERE iso2 = 'BR'")).scalar_one()
        if "BR" not in done_countries:
            qid = next(c["qid"] for c in wikidata_world.fetch_countries() if c["iso2"] == "BR")
            expected = wikidata_world.count_people(qid)
            people, returned = wikidata_world.fetch_people(qid, expected)
            if returned == expected:
                for start in range(0, len(people), 1000):
                    bulk_upsert_persons(session, people[start : start + 1000], br_id)
                session.commit()
                with _WORLD_DONE.open("a") as f:
                    f.write("BR\n")
            print(f"brazil: {len(people)} Wikidata politicians ({returned}/{expected})")

        deputies = br_camara.fetch_deputies()
        person_ids = bulk_upsert_people_by_source(session, deputies, br_id, "camara")
        session.commit()
        print(f"brazil: {len(deputies)} deputies")

        done_years = set(_BR_DONE.read_text().split()) if _BR_DONE.exists() else set()
        this_year = date.today().year
        terms: dict[tuple[str, int], dict] = {}
        votes = 0
        for year in range(br_camara.FIRST_YEAR, this_year + 1):
            if str(year) in done_years and year != this_year:
                continue
            events, casts = br_camara.fetch_year(year)
            event_ids = bulk_upsert_vote_events(
                session,
                [
                    CanonicalVoteEvent(external_id=e["camara_id"], chamber="BR Chamber", date=e["date"],
                                       question=e["question"], description=e["description"], result=e["result"])
                    for e in events
                ],
                source="camara",
            )
            session.commit()
            rows = []
            for c in casts:
                person_id = person_ids.get(c["deputy_camara_id"])
                if person_id is None:
                    continue
                rows.append({"vote_event_id": event_ids[c["event_camara_id"]], "person_id": person_id, "option": c["option"]})
                if c["legislature"]:
                    terms[(c["deputy_camara_id"], c["legislature"])] = c
            for start in range(0, len(rows), _VOTE_CAST_BATCH):
                bulk_upsert_vote_casts(session, rows[start : start + _VOTE_CAST_BATCH])
                session.commit()
            with _BR_DONE.open("a") as f:
                f.write(f"{year}\n")
            votes += len(rows)
            print(f"brazil: {year}: {len(events)} roll calls, {len(rows)} votes")

        # one term per (deputy, legislature) seen voting; deputies who never voted
        # since 2003 get one span from their first to last legislature, no party
        party_ids = bulk_upsert_parties(session, {t["party"] for t in terms.values() if t["party"]}, br_id)
        term_rows = []
        for (camara_id, legislature), c in terms.items():
            start, end = br_camara.legislature_dates(legislature)
            term_rows.append({"person_id": person_ids[camara_id], "chamber": "BR Chamber", "party_id": party_ids.get(c["party"]),
                              "district": c["state"], "start_date": start, "end_date": end})
        for start in range(0, len(term_rows), 1000):
            bulk_upsert_terms(session, term_rows[start : start + 1000])
            session.commit()

        # from the database, not this run: earlier (resumed) runs wrote terms too
        has_term = set(
            session.execute(select(Term.person_id).where(Term.body_id == BR_CHAMBER_ID).distinct()).scalars()
        )
        span_rows = []
        for d in deputies:
            person_id = person_ids.get(d["source_id"])
            if person_id and person_id not in has_term and d["first_legislature"]:
                start, _ = br_camara.legislature_dates(d["first_legislature"])
                _, end = br_camara.legislature_dates(d["last_legislature"] or d["first_legislature"])
                span_rows.append({"person_id": person_id, "chamber": "BR Chamber", "party_id": None,
                                  "district": None, "start_date": start, "end_date": end})
        for start in range(0, len(span_rows), 1000):
            bulk_upsert_terms(session, span_rows[start : start + 1000])
            session.commit()
    return {"deputies": len(deputies), "votes": votes, "terms": len(term_rows) + len(span_rows)}


ROLL_CALL_DIM1 = uuid.UUID("00000000-0000-0000-0000-000000000103")
ROLL_CALL_DIM2 = uuid.UUID("00000000-0000-0000-0000-000000000104")


def run_brazil_scores() -> int:
    """Places every deputy per legislature with our roll-call scaling
    (validated against DW-NOMINATE on US data, r > 0.95). Direction: PT, the
    one major party present since 2003, is put on the left. Appends one score
    per deputy per legislature (model_version camara-svd-<legislature>), so
    each chart compares deputies who served together.
    """
    now = datetime.now(timezone.utc)
    total = 0
    with get_session() as session:
        for legislature in range(52, br_camara.CURRENT_LEGISLATURE + 1):
            start, end = br_camara.legislature_dates(legislature)
            rows = session.execute(
                select(VoteCast.person_id, VoteCast.vote_event_id, VoteCast.option)
                .join(VoteEvent, VoteEvent.id == VoteCast.vote_event_id)
                .where(
                    VoteEvent.body_id == BR_CHAMBER_ID,
                    VoteEvent.date >= start,
                    VoteEvent.date <= (end or date.today()),
                    VoteCast.option.in_(["yes", "no"]),
                )
            ).all()
            votes: dict = {}
            for person, event, option in rows:
                votes.setdefault(person, {})[event] = 1 if option == "yes" else -1
            pt = set(
                session.execute(
                    select(Term.person_id).join(Party, Party.id == Term.party_id)
                    .where(Term.body_id == BR_CHAMBER_ID, Term.start_date == start, Party.name == "PT")
                ).scalars()
            )
            placed = estimate(votes, anchor=pt)
            score_rows = []
            for person, (d1, d2, n) in placed.items():
                for axis_id, value in ((ROLL_CALL_DIM1, -d1), (ROLL_CALL_DIM2, d2)):  # -d1: PT anchored positive, flipped left
                    score_rows.append({"person_id": person, "axis_id": axis_id, "method": "votes", "value": value,
                                       "n_evidence": n, "computed_at": now, "model_version": f"camara-svd-{legislature}"})
            insert_scores(session, score_rows)
            session.commit()
            total += len(placed)
            print(f"brazil scores: legislature {legislature}: {len(placed)} deputies placed")
    return total


def run_eu_parliament() -> dict[str, int]:
    """MEPs, their group terms, main roll-call votes since 2019 and a per-term
    placement from those votes (same scaling as Brazil). MEPs are matched to
    their Wikidata person through the EP ID on Wikidata (P1186), else by name +
    birth date in their country, else added. Safe to rerun.
    """
    members = eu_parliament.fetch_members()
    ep_qids = {
        _literal_or(ep): wikidata_world._iri_tail(p)
        for p, ep in wikidata_world._query_tsv("SELECT ?p ?ep WHERE { ?p wdt:P1186 ?ep }")
    }
    now = datetime.now(timezone.utc)
    with get_session() as session:
        # Wikidata twin first: stamps the EP ID so the name fallback isn't needed
        pairs = [(ep_qids[m["source_id"]], m["source_id"]) for m in members if m["source_id"] in ep_qids]
        session.execute(
            text(
                "UPDATE person p SET source_ids = p.source_ids || jsonb_build_object('ep', v.ep) "
                "FROM unnest(CAST(:q AS text[]), CAST(:e AS text[])) AS v(qid, ep) "
                "WHERE p.wikidata_qid = v.qid AND NOT p.source_ids ? 'ep'"
            ),
            {"q": [q for q, _ in pairs], "e": [e for _, e in pairs]},
        )
        iso_to_id = dict(session.execute(text("SELECT iso2, id FROM country")).all())
        person_ids: dict[str, uuid.UUID] = {}
        for iso2 in {m["iso2"] for m in members if m["iso2"] in iso_to_id}:
            person_ids.update(
                bulk_upsert_people_by_source(session, [m for m in members if m["iso2"] == iso2], iso_to_id[iso2], "ep")
            )
        session.commit()

        groups = bulk_upsert_parties(session, {t["group"] for m in members for t in m["terms"]}, iso_to_id["EU"])
        bulk_upsert_terms(session, [
            {"person_id": person_ids[m["source_id"]], "chamber": "EU Parliament", "party_id": groups[t["group"]],
             "district": m["iso2"], "start_date": t["start_date"], "end_date": t["end_date"]}
            for m in members if m["source_id"] in person_ids for t in m["terms"]
        ])
        session.commit()
        print(f"eu: {len(person_ids)} MEPs ({len(pairs)} matched through Wikidata)")

        events, casts = eu_parliament.fetch_votes()
        event_ids = bulk_upsert_vote_events(
            session,
            [CanonicalVoteEvent(external_id=e["ep_id"], chamber="EU Parliament", date=e["date"], question=e["question"],
                                description=e["description"], result=e["result"], bill_external_id=e["reference"])
             for e in events],
            source="ep",
        )
        session.commit()
        rows = [
            {"vote_event_id": event_ids[c["event_ep_id"]], "person_id": person_ids[c["member_ep_id"]], "option": c["option"]}
            for c in casts if c["member_ep_id"] in person_ids
        ]
        for start in range(0, len(rows), _VOTE_CAST_BATCH):
            bulk_upsert_vote_casts(session, rows[start : start + _VOTE_CAST_BATCH])
            session.commit()
        print(f"eu: {len(events)} roll calls, {len(rows)} votes")

    return {"meps": len(person_ids), "votes": len(rows), "placed": run_eu_scores()}


# group labels as stored in party.name (from HowTheyVote's groups.csv)
_EP_LEFT = ("The Left in the European Parliament", "Greens/European Free Alliance")
_EP_RIGHT = ("European Conservatives and Reformists", "Patriots for Europe", "Europe of Sovereign Nations", "Identity and Democracy")


def _score_chamber(body_id: uuid.UUID, periods: dict, model_prefix: str, left: tuple, right: tuple,
                   also_right: tuple = ()) -> int:
    """One placement per member per period (a term or parliament) from that
    chamber's yes/no votes, turned to run from the `left` parties' members to
    the `right` ones' (party names as on their terms), since a chamber's main
    split isn't always left/right (EU: pro/anti-EU; UK 2017-19: Brexit).

    Sanity check: every left party must end up left of every right party
    (`also_right` parties are checked but don't steer). A period that fails
    (e.g. Bundestag 2021-25, whose few named votes split coalition from
    opposition) is not stored; those members keep their party-based placement.
    """
    now = datetime.now(timezone.utc)
    total = 0
    with get_session() as session:
        for label, (start, end) in periods.items():
            votes: dict = {}
            for person, event, option in session.execute(
                select(VoteCast.person_id, VoteCast.vote_event_id, VoteCast.option)
                .join(VoteEvent, VoteEvent.id == VoteCast.vote_event_id)
                .where(VoteEvent.body_id == body_id, VoteEvent.date.between(start, end), VoteCast.option.in_(["yes", "no"]))
            ):
                votes.setdefault(person, {})[event] = 1 if option == "yes" else -1
            groups: dict[str, set] = {}
            for person, name in session.execute(
                select(Term.person_id, Party.name).join(Party, Party.id == Term.party_id)
                .where(Term.body_id == body_id, Term.start_date <= end, func.coalesce(Term.end_date, date.today()) >= start)
            ):
                groups.setdefault(name, set()).add(person)
            # one set per party: each party counts equally, however big
            left_sets = [groups[g] for g in left if g in groups]
            right_sets = [groups[g] for g in right if g in groups]
            estimated = estimate(votes)
            if not estimated or not any(g & estimated.keys() for g in left_sets) or not any(g & estimated.keys() for g in right_sets):
                print(f"{model_prefix}: {label}: not enough data to place")
                continue
            placed = orient(estimated, left_sets, right_sets)

            def mean_x(members: set) -> float | None:
                xs = [placed[p][0] for p in members if p in placed]
                return sum(xs) / len(xs) if len(xs) >= 2 else None

            left_means = [m for g in left if g in groups and (m := mean_x(groups[g])) is not None]
            right_means = [m for g in right + also_right if g in groups and (m := mean_x(groups[g])) is not None]
            if left_means and right_means and max(left_means) >= min(right_means):
                print(f"{model_prefix}: {label}: votes don't separate left from right here; not stored")
                continue
            insert_scores(session, [
                {"person_id": person, "axis_id": axis_id, "method": "votes", "value": value, "n_evidence": n,
                 "computed_at": now, "model_version": f"{model_prefix}-{label}"}
                for person, (d1, d2, n) in placed.items()
                for axis_id, value in ((ROLL_CALL_DIM1, d1), (ROLL_CALL_DIM2, d2))
            ])
            session.commit()
            total += len(placed)
            print(f"{model_prefix}: {label}: {len(placed)} placed")
    return total


def run_eu_scores() -> int:
    """One placement per MEP per term from main votes. The chamber's main
    split is pro-/anti-EU, so the scale runs from the left groups (The Left,
    Greens) to the right ones (ECR, Patriots, ESN, ID)."""
    return _score_chamber(EP_ID, {"9": (date(2019, 7, 2), date(2024, 7, 15)), "10": (date(2024, 7, 16), date.today())},
                          "ep-svd", _EP_LEFT, _EP_RIGHT)


def _import_roll_calls(chamber: str, body_id: uuid.UUID, iso2: str, source: str, wikidata_prop: str | None,
                       events: list[dict], casts: list[dict]) -> dict[str, uuid.UUID]:
    """Shared loader for a parliament's roll calls. events: [{id, date,
    question, description, result}]; casts: [{event_id, member_id, option,
    name, party}]. Members are matched to their Wikidata person through the
    parliament's ID on Wikidata (`wikidata_prop`), else by name in the country,
    else added. Terms: one per member and party, first to last vote."""
    qid_by_member = {_literal_or(i): wikidata_world._iri_tail(p)
                     for p, i in wikidata_world._query_tsv(f"SELECT ?p ?id WHERE {{ ?p wdt:{wikidata_prop} ?id }}")
                     } if wikidata_prop else {}  # no Wikidata property: name matching only
    members = {c["member_id"]: c for c in casts}  # last seen name/party
    with get_session() as session:
        pairs = [(qid_by_member[m], m) for m in members if m in qid_by_member]
        session.execute(
            text(f"UPDATE person p SET source_ids = p.source_ids || jsonb_build_object('{source}', v.mid) "
                 "FROM unnest(CAST(:q AS text[]), CAST(:m AS text[])) AS v(qid, mid) "
                 f"WHERE p.wikidata_qid = v.qid AND NOT p.source_ids ? '{source}'"),
            {"q": [q for q, _ in pairs], "m": [m for _, m in pairs]},
        )
        country_id = session.execute(text("SELECT id FROM country WHERE iso2 = :c"), {"c": iso2}).scalar_one()
        person_ids = bulk_upsert_people_by_source(session, [
            {"source_id": m, "full_name": c["name"], "birth_date": c.get("birth_date"), "photo_url": c.get("photo_url")} for m, c in members.items()
        ], country_id, source)
        session.commit()

        event_ids = bulk_upsert_vote_events(session, [
            CanonicalVoteEvent(external_id=e["id"], chamber=chamber, date=e["date"], question=e["question"],
                               description=e["description"], result=e["result"]) for e in events
        ], source=source)
        session.commit()
        # one vote per member per roll call (a member can be listed twice, e.g. as voter and teller)
        rows = list({(event_ids[c["event_id"]], person_ids[c["member_id"]]): {
            "vote_event_id": event_ids[c["event_id"]], "person_id": person_ids[c["member_id"]], "option": c["option"]}
            for c in casts if c["member_id"] in person_ids}.values())
        for start in range(0, len(rows), _VOTE_CAST_BATCH):
            bulk_upsert_vote_casts(session, rows[start : start + _VOTE_CAST_BATCH])
            session.commit()

        event_date = {e["id"]: e["date"] for e in events}
        latest = max(event_date.values())
        spans: dict[tuple, list] = {}
        for c in casts:
            if c["member_id"] in person_ids and c["party"]:
                d = event_date[c["event_id"]]
                span = spans.setdefault((c["member_id"], c["party"]), [d, d])
                span[0], span[1] = min(span[0], d), max(span[1], d)
        party_ids = bulk_upsert_parties(session, {p for _, p in spans}, country_id)
        bulk_upsert_terms(session, [
            {"person_id": person_ids[m], "body_id": body_id, "party_id": party_ids[p], "district": None,
             "start_date": first, "end_date": None if (latest - last).days < 90 else last}
            for (m, p), (first, last) in spans.items()
        ])
        session.commit()
    print(f"{source}: {len(members)} members ({len(pairs)} via Wikidata), {len(events)} roll calls, {len(rows)} votes")
    return person_ids


_UK_PARLIAMENTS = {"2015": (date(2015, 5, 7), date(2017, 6, 7)), "2017": (date(2017, 6, 8), date(2019, 12, 11)),
                   "2019": (date(2019, 12, 12), date(2024, 7, 3)), "2024": (date(2024, 7, 4), date.today())}


_CA_PARLIAMENTS = {
    "38": (date(2004, 10, 4), date(2005, 11, 29)), "39": (date(2006, 4, 3), date(2008, 9, 7)),
    "40": (date(2008, 11, 18), date(2011, 3, 26)), "41": (date(2011, 6, 2), date(2015, 8, 2)),
    "42": (date(2015, 12, 3), date(2019, 9, 11)), "43": (date(2019, 12, 5), date(2021, 8, 15)),
    "44": (date(2021, 11, 22), date(2025, 3, 23)), "45": (date(2025, 5, 26), date.today()),
}


def run_ca_commons() -> dict[str, int]:
    """Canada's House of Commons divisions since 2004, then one placement per
    MP per parliament, from the left parties (NDP, Bloc, Greens, Liberals) to
    the Conservatives, each party weighted equally."""
    events, casts = ca_commons.fetch_all()
    person_ids = _import_roll_calls("CA Commons", CA_COMMONS_ID, "CA", "cacommons", None, events, casts)
    placed = _score_chamber(CA_COMMONS_ID, _CA_PARLIAMENTS, "cacommons-svd",
                            ("NDP", "Bloc Québécois", "Green Party", "Liberal"), ("Conservative",))
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


_DE_LEFT = ("DIE LINKE", "BÜNDNIS 90/DIE GRÜNEN", "SPD", "BSW")  # spellings normalized in de_bundestag._party
_DE_RIGHT = ("CDU/CSU", "AfD")  # FDP is checked, not an anchor: it governed with SPD/Greens in 2021-25


def run_de_bundestag() -> dict[str, int]:
    """German Bundestag named votes since 2005, then one placement per member
    per period, from the left parties (Linke, Greens, SPD, BSW) to the right
    ones (CDU/CSU, AfD, FDP), each party weighted equally."""
    events, casts = de_bundestag.fetch_all()
    person_ids = _import_roll_calls("DE Bundestag", DE_BUNDESTAG_ID, "DE", "abgeordnetenwatch", de_bundestag.WIKIDATA_PROP,
                                    events, casts)
    periods = {str(k): (start, end or date.today()) for k, (start, end) in de_bundestag.PERIODS.items()}
    placed = _score_chamber(DE_BUNDESTAG_ID, periods, "bundestag-svd", _DE_LEFT, _DE_RIGHT, also_right=("FDP",))
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


_FR_LEFT = ("LFI-NFP", "LFI - NUPES", "EcoS", "Ecolo - NUPES", "SOC", "GDR", "GDR - NUPES")
_FR_RIGHT = ("RN", "LR", "DR", "UDR")


def run_fr_assemblee() -> dict[str, int]:
    """France's Assemblée nationale recorded votes since 2022, then one
    placement per deputy per legislature, from the left groups (LFI,
    Ecologists, Socialists, GDR) to the right ones (RN, LR/DR, UDR), each
    group weighted equally."""
    events, casts = fr_assemblee.fetch_all()
    person_ids = _import_roll_calls("FR Assemblee", FR_ASSEMBLEE_ID, "FR", "assemblee", fr_assemblee.WIKIDATA_PROP,
                                    events, casts)
    periods = {str(k): (start, end or date.today()) for k, (start, end) in fr_assemblee.LEGISLATURES.items()}
    placed = _score_chamber(FR_ASSEMBLEE_ID, periods, "assemblee-svd", _FR_LEFT, _FR_RIGHT)
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


_BR_LEFT = ("PT", "PSOL", "PCdoB", "PSB", "PDT", "REDE")
_BR_RIGHT = ("PL", "PP", "NOVO", "REPUBLICANOS", "UNIÃO", "DEM", "PFL", "PSL")


def run_br_senate() -> dict[str, int]:
    """Brazil's Federal Senate roll calls since 2003, then one placement per
    senator per legislature, from the left parties (PT, PSOL, PCdoB, PSB, PDT,
    Rede) to the right ones (PL, PP, Novo, Republicanos, União/DEM/PFL, PSL),
    each party weighted equally."""
    events, casts = br_senado.fetch_all()
    person_ids = _import_roll_calls("BR Senate", BR_SENATE_ID, "BR", "senado", None, events, casts)
    periods = {}
    for legislature in range(52, br_camara.CURRENT_LEGISLATURE + 1):
        start, end = br_camara.legislature_dates(legislature)
        periods[str(legislature)] = (start, end or date.today())
    placed = _score_chamber(BR_SENATE_ID, periods, "senado-svd", _BR_LEFT, _BR_RIGHT)
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


_ES_LEFT = ("GS", "GSUMAR", "GR", "GEH Bildu", "GCUP-EC-GC", "GCUP-EC-GC (Unidas Podemos)")
_ES_RIGHT = ("GP", "GVOX")


def run_es_congreso() -> dict[str, int]:
    """Spain's Congreso recorded votes since December 2019, then one placement
    per deputy per legislature, from the left groups (Socialists, Sumar /
    Unidas Podemos, ERC, Bildu) to the right ones (PP, Vox), each weighted equally."""
    events, casts = es_congreso.fetch_all()
    person_ids = _import_roll_calls("ES Congreso", ES_CONGRESO_ID, "ES", "congreso", None, events, casts)
    periods = {k: (start, end or date.today()) for k, (start, end) in es_congreso.LEGISLATURES.items()}
    placed = _score_chamber(ES_CONGRESO_ID, periods, "congreso-svd", _ES_LEFT, _ES_RIGHT)
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


def _periods(terms: dict) -> dict:
    return {k: (start, end or date.today()) for k, (start, end) in terms.items()}


def run_se_riksdag() -> dict[str, int]:
    """Sweden's Riksdag votes since 2010, one placement per member per term,
    from the red-green parties to the Moderates, Christian Democrats and
    Sweden Democrats. The Liberals are checked, not anchors; the Centre Party
    switched sides in 2019, so it's neither."""
    events, casts = se_riksdag.fetch_all()
    person_ids = _import_roll_calls("SE Riksdag", SE_RIKSDAG_ID, "SE", "riksdag", se_riksdag.WIKIDATA_PROP, events, casts)
    placed = _score_chamber(SE_RIKSDAG_ID, _periods(se_riksdag.TERMS), "riksdag-svd", ("V", "S", "MP"), ("M", "KD", "SD"),
                            also_right=("L", "FP"))
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


def run_it_camera() -> dict[str, int]:
    """Italy's Chamber of Deputies: final votes on bills since 2018, one
    placement per deputy per legislature, from PD and the Greens/Left to
    Brothers of Italy and Lega (Forza Italia checked, not an anchor; the Five
    Star Movement governed with both sides, so it's neither)."""
    events, casts = it_camera.fetch_all()
    person_ids = _import_roll_calls("IT Camera", IT_CAMERA_ID, "IT", "camera", it_camera.WIKIDATA_PROP, events, casts)
    placed = _score_chamber(IT_CAMERA_ID, {"2018": it_camera.LEGISLATURES["18"], "2022": (it_camera.LEGISLATURES["19"][0], date.today())},
                            "camera-svd", ("PD", "PD-IDP", "LEU", "AVS"), ("FDI", "LEGA"), also_right=("FI", "FI-PPE", "NM-M"))
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


def run_nl_tweede_kamer() -> dict[str, int]:
    """The Dutch House of Representatives since 2021, one placement per member
    per term, from the left parties (SP, GroenLinks, PvdA, their merged group,
    Party for the Animals) to PVV, FvD and JA21 (VVD, SGP and BBB checked, not
    anchors: VVD governed with D66 in 2021-23). Most votes are per party group,
    so members of one group mostly share a placement."""
    events, casts = nl_tweede_kamer.fetch_all()
    person_ids = _import_roll_calls("NL Tweede Kamer", NL_TWEEDE_KAMER_ID, "NL", "tweedekamer", None, events, casts)
    placed = _score_chamber(NL_TWEEDE_KAMER_ID, _periods(nl_tweede_kamer.TERMS), "tk-svd",
                            ("SP", "GL", "PvdA", "GroenLinks-PvdA", "PRO", "PvdD"), ("PVV", "FVD", "JA21"),
                            also_right=("VVD", "SGP", "BBB"))
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


def _cl_bill_titles() -> int:
    """Gives Chilean votes their bill's name (they arrive as "Boletín N° 17286-05"), for every year loaded."""
    titles = cl_camara.bill_titles()
    with get_session() as session:
        rows = [{"id": i, "d": titles[b]} for i, q in session.execute(text(
            "SELECT id, question FROM vote_event WHERE body_id = :b AND description IS NULL"), {"b": CL_CAMARA_ID})
            if (b := cl_camara.bulletin(q)) in titles]
        if rows:
            session.execute(text("UPDATE vote_event SET description = :d WHERE id = :id"), rows)
        session.commit()
    print(f"camara cl: {len(rows)} votes given their bill's name")
    return len(rows)


def run_cl_camara() -> dict[str, int]:
    """Chile's Chamber of Deputies: votes on bills since 2018, one placement per
    deputy per term, from the Communist Party, Frente Amplio, RD, Comunes and
    the Socialists to UDI, RN and the Republicans (Evopoli, PSC and the
    Libertarians checked, not anchors; the centre parties are neither)."""
    with get_session() as session:  # ~7 s per vote on their side: after the first full load, only refresh the last two years
        loaded = session.execute(select(func.count()).select_from(VoteEvent).where(VoteEvent.body_id == CL_CAMARA_ID)).scalar_one()
    events, casts = cl_camara.fetch_all(date.today().year - 1 if loaded else cl_camara.FIRST_YEAR)
    person_ids = _import_roll_calls("CL Camara", CL_CAMARA_ID, "CL", "clcamara", None, events, casts)
    _cl_bill_titles()
    placed = _score_chamber(CL_CAMARA_ID, _periods(cl_camara.TERMS), "clcamara-svd",
                            ("PC", "FA", "RD", "COMUNES", "PS"), ("UDI", "RN", "PREP"), also_right=("EVOP", "PSC", "PNL"))
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


def run_ar_diputados() -> dict[str, int]:
    """Argentina's Chamber of Deputies, recorded votes 2011-2018 (all that's
    published), one placement per deputy per two-year period, from the
    Peronist Front for Victory, Socialists and the Left Front to PRO (the
    Radicals switched from opposition to PRO's coalition in 2015, so neither)."""
    events, casts = ar_diputados.fetch_all()
    person_ids = _import_roll_calls("AR Diputados", AR_DIPUTADOS_ID, "AR", "hcdn", None, events, casts)
    placed = _score_chamber(AR_DIPUTADOS_ID, ar_diputados.PERIODS, "hcdn-svd",
                            ("Frente para la Victoria - PJ", "Partido Socialista", "Fte. de Izquierda y de los Trabajadores", "Libres del Sur"),
                            ("PRO", "Unión PRO", "Propuesta Republicana"))  # PRO's bloc names over the years
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


def run_au_reps() -> dict[str, int] | str:
    """Australia's House of Representatives since 2016 (They Vote For You),
    one placement per member per parliament, from Labor and the Greens to the
    Liberals and Nationals. Skipped until THEYVOTEFORYOU_API_KEY is set."""
    if not settings.theyvoteforyou_api_key:
        return "au: skipped, set THEYVOTEFORYOU_API_KEY (free at theyvoteforyou.org.au)"
    events, casts = au_reps.fetch_all(settings.theyvoteforyou_api_key)
    person_ids = _import_roll_calls("AU Reps", AU_REPS_ID, "AU", "aureps", None, events, casts)
    placed = _score_chamber(AU_REPS_ID, _periods(au_reps.PARLIAMENTS), "aureps-svd",
                            ("Australian Labor Party", "Australian Greens"),
                            ("Liberal Party", "National Party", "Liberal National Party"))
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


def run_mx_diputados() -> dict[str, int]:
    """Mexico's Chamber of Deputies since 2021 (65th and 66th legislatures),
    one placement per deputy per legislature, from Morena and PT to PAN (PRI
    checked, not an anchor)."""
    events, casts = mx_diputados.fetch_all()
    person_ids = _import_roll_calls("MX Diputados", MX_DIPUTADOS_ID, "MX", "mxdiputados", None, events, casts)
    placed = _score_chamber(MX_DIPUTADOS_ID, {str(first.year): (first, last or date.today())
                                             for _, _, first, last in mx_diputados.LEGISLATURES.values()},
                            "mxdip-svd", ("MORENA", "PT"), ("PAN",), also_right=("PRI",))
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


def run_pl_sejm() -> dict[str, int]:
    """Poland's Sejm since 2019, one placement per MP per term, from Lewica and
    Razem to PiS and the Confederation."""
    events, casts = pl_sejm.fetch_all([max(pl_sejm.TERMS, key=int)] if _loaded(PL_SEJM_ID) else None)  # history is fixed
    person_ids = _import_roll_calls("PL Sejm", PL_SEJM_ID, "PL", "sejm", None, events, casts)
    placed = _score_chamber(PL_SEJM_ID, {k: (s, e or date.today()) for k, (s, e) in pl_sejm.TERMS.items()}, "sejm-svd",
                            ("Lewica", "Razem"), ("PiS", "Konfederacja", "Konfederacja_KP"))
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


def run_ie_dail() -> dict[str, int]:
    """Ireland's Dáil since 2016, one placement per TD per Dáil, from Sinn Féin,
    Labour, the Social Democrats and People Before Profit to Fine Gael and
    Fianna Fáil (the Greens governed with both in 2020-24, so neither)."""
    events, casts = ie_dail.fetch_all()
    person_ids = _import_roll_calls("IE Dail", IE_DAIL_ID, "IE", "oireachtas", None, events, casts)
    placed = _score_chamber(IE_DAIL_ID, {str(s.year): (s, e or date.today()) for s, e in ie_dail.DAILS.values()}, "dail-svd",
                            ("Sinn Féin", "Labour Party", "Social Democrats", "People Before Profit-Solidarity",
                             "Solidarity-People Before Profit", "People Before Profit"), ("Fine Gael", "Fianna Fáil"))
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


def _loaded(body_id: uuid.UUID) -> bool:
    with get_session() as session:
        return session.execute(select(VoteEvent.id).where(VoteEvent.body_id == body_id).limit(1)).first() is not None


def run_fi_eduskunta() -> dict[str, int]:
    """Finland's Eduskunta since 2019, one placement per MP per term, from the
    Social Democrats, Left Alliance and Greens to the National Coalition and
    the Finns (Christian Democrats checked, not an anchor; Centre and the
    Swedish People's Party are neither). After the first load, monthly runs
    refresh the last two years (two requests per vote)."""
    events, casts = fi_eduskunta.fetch_all(date.today().year - 1 if _loaded(FI_EDUSKUNTA_ID) else fi_eduskunta.FIRST_YEAR)
    person_ids = _import_roll_calls("FI Eduskunta", FI_EDUSKUNTA_ID, "FI", "eduskunta", None, events, casts)
    placed = _score_chamber(FI_EDUSKUNTA_ID, _periods(fi_eduskunta.TERMS), "eduskunta-svd",
                            ("sd", "vas", "vihr"), ("kok", "ps"), also_right=("kd",))
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


def run_dk_folketing() -> dict[str, int]:
    """Denmark's Folketing since 2019, one placement per member per term, from
    the Red-Green Alliance, SF and the Alternative to Liberal Alliance, the
    Danish People's Party, Conservatives, Denmark Democrats and New Right (the
    governing centre, S, V and the Moderates, and the Social Liberals are
    neither). A member's party is their current one."""
    events, casts = dk_folketing.fetch_all(date.today() - timedelta(days=400) if _loaded(DK_FOLKETING_ID) else dk_folketing.FIRST_DAY)
    person_ids = _import_roll_calls("DK Folketing", DK_FOLKETING_ID, "DK", "folketing", None, events, casts)
    placed = _score_chamber(DK_FOLKETING_ID, _periods(dk_folketing.TERMS), "ft-svd",
                            ("EL", "SF", "ALT"), ("LA", "DF", "KF", "DD", "NB"))
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


def run_no_storting() -> dict[str, int]:
    """Norway's Storting since 2021, one placement per representative per term,
    from the Socialist Left, Red and the Greens to the Progress Party and the
    Conservatives (Christian Democrats and Liberals checked, not anchors;
    Labour and the Centre Party are neither)."""
    events, casts = no_storting.fetch_all(date.today().year - 2 if _loaded(NO_STORTING_ID) else no_storting.FIRST_SESSION)
    person_ids = _import_roll_calls("NO Storting", NO_STORTING_ID, "NO", "storting", no_storting.WIKIDATA_PROP, events, casts)
    placed = _score_chamber(NO_STORTING_ID, _periods(no_storting.TERMS), "storting-svd",
                            ("SV", "R", "MDG"), ("FrP", "H"), also_right=("KrF", "V"))
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


def run_ch_nationalrat() -> dict[str, int]:
    """Switzerland's National Council since 2019, one placement per councillor
    per legislative period, from the Social Democrats and Greens to the SVP and
    FDP (Green Liberals and the Centre are neither)."""
    events, casts = ch_nationalrat.fetch_all([max(ch_nationalrat.PERIODS, key=int)] if _loaded(CH_NR_ID) else None)
    person_ids = _import_roll_calls("CH Nationalrat", CH_NR_ID, "CH", "parlch", ch_nationalrat.WIKIDATA_PROP, events, casts)
    placed = _score_chamber(CH_NR_ID, {str(s.year): (s, e or date.today()) for s, e in ch_nationalrat.PERIODS.values()},
                            "nr-svd", ("S", "G"), ("V", "RL"))
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


def run_cz_psp() -> dict[str, int]:
    """Czechia's Chamber of Deputies since 2017, one placement per deputy per
    term, from ANO, the Social Democrats and Communists to ODS and TOP09
    (KDU-ČSL checked, not an anchor). ANO is the economic left of ODS (pensions,
    spending); a term where these don't separate is not stored."""
    events, casts = cz_psp.fetch_all()
    person_ids = _import_roll_calls("CZ PSP", CZ_PSP_ID, "CZ", "psp", None, events, casts)
    placed = _score_chamber(CZ_PSP_ID, _periods(cz_psp.TERMS), "psp-svd",
                            ("ANO", "ANO2011", "ČSSD", "KSČM"), ("ODS", "TOP09"), also_right=("KDU-ČSL",))
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


def run_pt_assembleia() -> dict[str, int]:
    """Portugal's Assembly since 2022, one placement per deputy per legislature,
    from the Communists, Left Bloc, Livre and Greens to Chega, the Liberal
    Initiative and CDS (PSD checked, not an anchor; PS governed with a majority
    in 2022-24, so neither). Votes are per party, so a party's deputies share a
    placement."""
    events, casts = pt_assembleia.fetch_all()
    person_ids = _import_roll_calls("PT Assembleia", PT_AR_ID, "PT", "assembleiapt", None, events, casts)
    placed = _score_chamber(PT_AR_ID, {str(s.year): (s, e or date.today()) for _, s, e in pt_assembleia.LEGISLATURES.values()},
                            "ptar-svd", ("PCP", "BE", "L", "PEV"), ("CH", "IL", "CDS-PP"), also_right=("PSD",))
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


def run_at_nationalrat() -> dict[str, int]:
    """Austria's National Council since 2017, one placement per MP per period,
    from the SPÖ and the Greens to the FPÖ (ÖVP checked, not an anchor). Votes
    are per party, so a party's MPs share a placement; a period where they
    split government/opposition rather than left/right is not stored."""
    events, casts = at_nationalrat.fetch_all()
    person_ids = _import_roll_calls("AT Nationalrat", AT_NR_ID, "AT", "parlat", None, events, casts)
    placed = _score_chamber(AT_NR_ID, {str(s.year): (s, e or date.today()) for s, e in at_nationalrat.PERIODS.values()},
                            "atnr-svd", ("S", "G"), ("F",), also_right=("V",))
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


def run_uk_commons() -> dict[str, int]:
    """UK House of Commons divisions since late 2016, then one placement per
    MP per parliament, turned to run from the left parties (Labour, Greens,
    Plaid, SNP) to the right ones (Conservatives, Reform, DUP), each party
    weighted equally (2017-19's main split was Brexit; since 2024, government
    vs opposition)."""
    events, casts = uk_commons.fetch_divisions(uk_commons.division_ids())
    events = [{**e, "id": e.pop("uk_id")} for e in events]
    casts = [{**c, "event_id": c.pop("event_uk_id")} for c in casts]
    person_ids = _import_roll_calls("UK Commons", UK_COMMONS_ID, "GB", "ukparl", uk_commons.WIKIDATA_PROP, events, casts)
    placed = _score_chamber(UK_COMMONS_ID, _UK_PARLIAMENTS, "ukparl-svd",
                            ("Labour", "Green Party", "Plaid Cymru", "Scottish National Party"),
                            ("Conservative", "Reform UK", "Democratic Unionist Party"))
    return {"members": len(person_ids), "roll_calls": len(events), "placed": placed}


def _literal_or(term: str) -> str:
    return wikidata_world._literal(term) or term


_BIO_DONE = Path(__file__).resolve().parents[2] / "bio_done.txt"


def _bio_chunk(people: list[tuple], model: str, now: datetime, langs: dict | None = None, done_file: Path = _BIO_DONE) -> int:
    """people: [(person_id, qid, name, country_id)] -> placements written.
    langs: {country_id: [language codes]} to read their own language's article first."""
    prefer = {q: langs.get(c, []) for _, q, _, c in people} if langs else None
    links = wikipedia_bios.fetch_sitelinks([q for _, q, _, _ in people], prefer)
    by_lang: dict[str, list[str]] = {}
    for lang, title in links.values():
        by_lang.setdefault(lang, []).append(title)
    intros = {}
    for lang, titles in by_lang.items():
        try:
            intros.update({(lang, t): x for t, x in wikipedia_bios.fetch_intros(lang, titles).items()})
        except (RuntimeError, httpx.HTTPError) as e:  # one odd edition must not sink the chunk
            print(f"bio: {lang}.wikipedia skipped: {str(e)[:100]}")
    todo = [(p, links[p[1]]) for p in people if p[1] in links and links[p[1]] in intros]
    rows, parties, failed = [], [], set()
    for start in range(0, len(todo), bio_coding.BATCH):
        batch = todo[start : start + bio_coding.BATCH]
        try:
            placed = bio_coding.place_batch([(p[2], intros[link]) for p, link in batch])
        except coding.ClaudeLimit as e:  # keep what this chunk placed; the rest waits for the next run
            print(f"bio: stopping chunk, Claude limit: {e}")
            failed.update(p[1] for p, _ in todo[start:])
            break
        except (RuntimeError, httpx.HTTPError, subprocess.TimeoutExpired) as e:
            print(f"bio: batch skipped: {str(e)[:120]}")
            failed.update(p[1] for p, _ in batch)  # not marked done: retried next run
            continue
        for i, est in placed.items():
            person_id, _, _, country_id = batch[i][0]
            for axis_id, key in ((LEFT_RIGHT, "x"), (AUTHORITY, "y")):
                if est[key] is not None:
                    rows.append({"person_id": person_id, "axis_id": axis_id, "method": "estimate", "value": est[key],
                                 "computed_at": now, "model_version": model})
            if est["party"] and country_id:
                parties.append({"p": person_id, "name": est["party"], "c": country_id})
    with get_session() as session:
        insert_scores(session, rows)
        # a party named in the biography: link it, and let it fill an axis the text didn't
        for r in parties:
            party = session.execute(text(
                """SELECT id, position, authority FROM party WHERE country_id = :c AND wikidata_qid IS NOT NULL
                   AND (lower(name) = lower(:name) OR lower(short_name) = lower(:name)) LIMIT 1"""), r).first()
            if not party:
                continue
            session.execute(text("UPDATE person SET party_id = :party WHERE id = :p AND party_id IS NULL"), {"party": party.id, "p": r["p"]})
            have = {x["axis_id"] for x in rows if x["person_id"] == r["p"]}
            insert_scores(session, [
                {"person_id": r["p"], "axis_id": axis_id, "method": "estimate", "value": float(value),
                 "computed_at": now, "model_version": f"wikidata-estimate-{now:%Y-%m}"}
                for axis_id, value in ((LEFT_RIGHT, party.position), (AUTHORITY, party.authority))
                if value is not None and axis_id not in have
            ])
        session.commit()
    with done_file.open("a") as f:
        f.write("".join(f"{q}\n" for _, q, _, _ in people if q not in failed))
    return len({r["person_id"] for r in rows})


_BIO_NATIVE_DONE = Path(__file__).resolve().parents[2] / "bio_native_done.txt"


def run_bio_native() -> int:
    """Second pass for everyone still unplaced, reading the Wikipedia article in
    their own country's language first (official languages from Wikidata): a
    French mayor or Finnish councillor often has only a short English article,
    or none, while their own-language one names the party. Countries whose only
    official language is English are skipped (the first pass read those)."""
    now = datetime.now(timezone.utc)
    model = f"wikipedia-ai-{now:%Y-%m}"
    rows = wikidata_world._query_tsv("SELECT ?iso ?code WHERE { ?c wdt:P297 ?iso ; wdt:P37 ?l . ?l wdt:P424 ?code }")
    by_iso: dict[str, list[str]] = {}
    for iso, code in rows:
        by_iso.setdefault(_literal_or(iso).upper(), []).append(_literal_or(code))
    done = set(_BIO_NATIVE_DONE.read_text().split()) if _BIO_NATIVE_DONE.exists() else set()
    with get_session() as session:
        langs = {cid: by_iso[iso] for iso, cid in session.execute(text("SELECT iso2, id FROM country")) if iso in by_iso}
        people = [tuple(r) for r in session.execute(text(
            """SELECT p.id, p.wikidata_qid, p.full_name, p.country_id FROM person p
               WHERE p.wikidata_qid IS NOT NULL AND NOT EXISTS (SELECT 1 FROM score s WHERE s.person_id = p.id)"""
        )) if r[1] not in done and langs.get(r[3], ["en"]) != ["en"]]
    print(f"bio native: {len(people)} people to try")
    chunks = [people[i : i + 1000] for i in range(0, len(people), 1000)]
    placed = 0
    with ThreadPoolExecutor(max_workers=12) as pool:
        futures = [pool.submit(_bio_chunk, c, model, now, langs, _BIO_NATIVE_DONE) for c in chunks]
        for n, future in enumerate(as_completed(futures), 1):
            try:
                placed += future.result()
            except Exception as e:  # noqa: BLE001 -- one bad chunk must not stop the rest; it stays undone
                print(f"bio native: chunk failed: {str(e)[:200]}")
            print(f"bio native: [{n}/{len(chunks)}] {placed} placed")
    return placed


def run_bio_estimates() -> int:
    """Everyone still unplaced: Claude reads the opening of their Wikipedia
    article (English, else another edition) and estimates both axes, or says it
    can't tell. Twelve chunks of 1,000 people in flight (mostly network waits). Resumable: people tried
    are listed in bio_done.txt."""
    now = datetime.now(timezone.utc)
    model = f"wikipedia-ai-{now:%Y-%m}"
    done = set(_BIO_DONE.read_text().split()) if _BIO_DONE.exists() else set()
    with get_session() as session:
        people = [tuple(r) for r in session.execute(text(
            """SELECT p.id, p.wikidata_qid, p.full_name, p.country_id FROM person p
               WHERE p.wikidata_qid IS NOT NULL AND NOT EXISTS (SELECT 1 FROM score s WHERE s.person_id = p.id)"""
        )) if r[1] not in done]
    print(f"bio: {len(people)} people to try")
    chunks = [people[i : i + 1000] for i in range(0, len(people), 1000)]
    placed = 0
    with ThreadPoolExecutor(max_workers=12) as pool:
        for n, future in enumerate(as_completed(pool.submit(_bio_chunk, c, model, now) for c in chunks), 1):
            try:
                placed += future.result()
            except Exception as e:  # noqa: BLE001 -- one bad chunk (API outage) must not stop the rest; it stays undone
                print(f"bio: chunk failed: {str(e)[:200]}")
            print(f"bio: [{n}/{len(chunks)}] {placed} placed")
    return placed


def run_fr_municipales() -> int:
    """Places unplaced French politicians (mostly mayors) by the political label
    of the list they led or were elected on in the 2014, 2020 and 2026
    municipal elections. 2026 entries match by name + birth date; 2014/2020 list
    leaders (no birth dates) by name + the town in their office ("Mayor of X").
    A label that is a party (PS, LR, RN...) uses that party's position and links
    the party; "various left/right" labels have a fixed left/right only.
    Latest election wins. Safe to rerun."""
    now = datetime.now(timezone.utc)
    model = f"fr-elections-{now:%Y-%m}"
    entries = fr_municipales.fetch_all()
    by_dob, by_town = {}, {}
    for e in sorted(entries, key=lambda e: e["year"]):  # later years overwrite
        key = _name_key(f"{e['first_name']} {e['last_name']}")
        if e["birth_date"]:
            by_dob[(key, e["birth_date"])] = e
        if e["commune"]:
            by_town[(key, _name_key(e["commune"]))] = e
    with get_session() as session:
        parties = {r.wikidata_qid: r for r in session.execute(
            select(Party.id, Party.wikidata_qid, Party.position, Party.authority)
            .where(Party.wikidata_qid.in_([v[1] for v in fr_municipales.NUANCES.values() if v[0] == "party"])))}
        people = session.execute(text(
            """SELECT p.id, p.full_name, p.birth_date, p.office FROM person p JOIN country c ON c.id = p.country_id
               WHERE c.iso2 = 'FR' AND NOT EXISTS (SELECT 1 FROM score s WHERE s.person_id = p.id)""")).all()
        rows, links = [], []
        for person_id, name, born, office in people:
            key = _name_key(name)
            town = office[len("Mayor of "):] if office and office.startswith("Mayor of ") else None
            e = (by_dob.get((key, born.isoformat())) if born else None) or (by_town.get((key, _name_key(town))) if town else None)
            if not e:
                continue
            spec = fr_municipales.NUANCES[e["nuance"]]
            if spec[0] == "party":
                party = parties.get(spec[1])
                if not party:
                    continue
                x, y = party.position, party.authority
                links.append({"p": person_id, "party": party.id})
            else:
                x, y = spec
            for axis_id, value in ((LEFT_RIGHT, x), (AUTHORITY, y)):
                if value is not None:
                    rows.append({"person_id": person_id, "axis_id": axis_id, "method": "estimate", "value": float(value),
                                 "computed_at": now, "model_version": model})
        for start in range(0, len(rows), 5000):
            insert_scores(session, rows[start : start + 5000])
        if links:
            session.execute(text("UPDATE person SET party_id = :party WHERE id = :p AND party_id IS NULL"), links)
        session.commit()
    placed = len({r["person_id"] for r in rows})
    print(f"fr municipales: {len(entries)} election entries, {len(people)} unplaced French politicians, {placed} placed")
    return placed


def run_br_tse() -> int:
    """Places unplaced Brazilian politicians by the party they last ran for in
    any election since 1994 (Superior Electoral Court candidate files), matched
    by civil or ballot name + birth date, and links that party. The party's
    position is the same one used everywhere else. Safe to rerun."""
    now = datetime.now(timezone.utc)
    with get_session() as session:
        people = session.execute(text(
            """SELECT p.id, p.full_name, p.birth_date FROM person p JOIN country c ON c.id = p.country_id
               WHERE c.iso2 = 'BR' AND p.birth_date IS NOT NULL
                 AND NOT EXISTS (SELECT 1 FROM score s WHERE s.person_id = p.id)""")).all()
        # Brazilian parties by short name ("PT", "PFL"), the most-followed one on a tie
        party_rows = session.execute(text(
            """SELECT DISTINCT ON (upper(pa.short_name)) upper(pa.short_name) AS sg, pa.id, pa.position, pa.authority
               FROM party pa JOIN country c ON c.id = pa.country_id
               LEFT JOIN (SELECT party_id, count(*) n FROM person GROUP BY party_id) m ON m.party_id = pa.id
               WHERE c.iso2 = 'BR' AND pa.wikidata_qid IS NOT NULL AND pa.short_name IS NOT NULL
               ORDER BY upper(pa.short_name), m.n DESC NULLS LAST""")).all()
    parties = {r.sg: r for r in party_rows}
    wanted = {(_name_key(name), born): pid for pid, name, born in people}
    found: dict = {}  # person_id -> (year, party)
    for year in br_tse.YEARS:
        n = 0
        for c in br_tse.candidates(year):
            for name in (c["name"], c["ballot_name"]):
                pid = wanted.get((_name_key(name), c["birth_date"])) if name and c["birth_date"] else None
                if pid and c["party"]:
                    found[pid] = (year, c["party"].upper())  # years run oldest first: latest wins
                    n += 1
                    break
        print(f"br tse: {year}: {n} matches ({len(found)} people so far)")
    rows, links = [], []
    for pid, (year, sg) in found.items():
        party = parties.get(sg)
        if not party:
            continue
        links.append({"p": pid, "party": party.id})
        for axis_id, value in ((LEFT_RIGHT, party.position), (AUTHORITY, party.authority)):
            if value is not None:
                rows.append({"person_id": pid, "axis_id": axis_id, "method": "estimate", "value": float(value),
                             "computed_at": now, "model_version": f"wikidata-estimate-{now:%Y-%m}"})
    with get_session() as session:
        for start in range(0, len(rows), 5000):
            insert_scores(session, rows[start : start + 5000])
        if links:
            session.execute(text("UPDATE person SET party_id = :party WHERE id = :p AND party_id IS NULL"), links)
        session.commit()
    placed = len({r["person_id"] for r in rows})
    print(f"br tse: {len(people)} unplaced with birth dates, {len(found)} found as candidates, {placed} placed")
    return placed


def _place_by_party_name(rows: list[tuple], iso2: str) -> int:
    """rows: [(person_id, party name as the source writes it)] for people with no
    placement yet: links the Wikidata party of that country whose name or short
    name matches (also "<name> Party"), and gives them its position."""
    now = datetime.now(timezone.utc)
    with get_session() as session:
        names = {n for _, n in rows if n}
        matches = dict(session.execute(text(
            """SELECT DISTINCT ON (lower(x.n)) x.n, pa.id FROM unnest(CAST(:names AS text[])) AS x(n)
               JOIN party pa ON pa.wikidata_qid IS NOT NULL
                AND (lower(pa.name) IN (lower(x.n), lower(x.n || ' party')) OR lower(pa.short_name) = lower(x.n))
               JOIN country c ON c.id = pa.country_id AND c.iso2 = :iso
               LEFT JOIN (SELECT party_id, count(*) n FROM person GROUP BY party_id) m ON m.party_id = pa.id
               ORDER BY lower(x.n), m.n DESC NULLS LAST"""), {"names": list(names), "iso": iso2}).all())
        positions = {r.id: r for r in session.execute(select(Party.id, Party.position, Party.authority)
                                                       .where(Party.id.in_(list(matches.values()))))}
        unplaced = set(session.execute(text(
            "SELECT p.id FROM person p WHERE p.id = ANY(:ids) AND NOT EXISTS (SELECT 1 FROM score s WHERE s.person_id = p.id)"),
            {"ids": [pid for pid, _ in rows]}).scalars())
        scores, links = [], []
        for pid, name in rows:
            party_id = matches.get(name)
            if pid not in unplaced or not party_id:
                continue
            links.append({"p": pid, "party": party_id})
            pos = positions[party_id]
            for axis_id, value in ((LEFT_RIGHT, pos.position), (AUTHORITY, pos.authority)):
                if value is not None:
                    scores.append({"person_id": pid, "axis_id": axis_id, "method": "estimate", "value": float(value),
                                   "computed_at": now, "model_version": f"wikidata-estimate-{now:%Y-%m}"})
        insert_scores(session, scores)
        if links:
            session.execute(text("UPDATE person SET party_id = :party WHERE id = :p AND party_id IS NULL"), links)
        session.commit()
    return len({s["person_id"] for s in scores})


def run_uk_members() -> int:
    """Past and present MPs and peers from Parliament's Members API, matched
    through their Parliament ID on Wikidata (P10428): unplaced ones get their
    latest party."""
    members = uk_commons.fetch_members()
    qid_by_member = {_literal_or(i): wikidata_world._iri_tail(p)
                     for p, i in wikidata_world._query_tsv(f"SELECT ?p ?id WHERE {{ ?p wdt:{uk_commons.WIKIDATA_PROP} ?id }}")}
    with get_session() as session:
        person_by_qid = dict(session.execute(text("SELECT wikidata_qid, id FROM person WHERE wikidata_qid = ANY(:q)"),
                                             {"q": list(qid_by_member.values())}).all())
    rows = [(person_by_qid[qid_by_member[m["member_id"]]], m["party"]) for m in members
            if m["member_id"] in qid_by_member and qid_by_member[m["member_id"]] in person_by_qid]
    placed = _place_by_party_name(rows, "GB")
    print(f"uk members: {len(members)} members, {len(rows)} matched, {placed} newly placed")
    return placed


def _apply_parties(person_party: dict) -> int:
    """{person_id: party_id} for people with no placement yet: links the party
    and gives them its position (same position as everywhere else)."""
    now = datetime.now(timezone.utc)
    with get_session() as session:
        positions = {r.id: r for r in session.execute(select(Party.id, Party.position, Party.authority)
                                                       .where(Party.id.in_(list(set(person_party.values())))))}
        scores = [{"person_id": pid, "axis_id": axis_id, "method": "estimate", "value": float(value),
                   "computed_at": now, "model_version": f"wikidata-estimate-{now:%Y-%m}"}
                  for pid, party_id in person_party.items()
                  for axis_id, value in ((LEFT_RIGHT, positions[party_id].position), (AUTHORITY, positions[party_id].authority))
                  if value is not None]
        for start in range(0, len(scores), 5000):
            insert_scores(session, scores[start : start + 5000])
        links = [{"p": pid, "party": party_id} for pid, party_id in person_party.items()]
        if links:
            session.execute(text("UPDATE person SET party_id = :party WHERE id = :p AND party_id IS NULL"), links)
        session.commit()
    return len({s["person_id"] for s in scores})


def run_fi_kuntavaalit() -> int:
    """Places unplaced Finnish politicians (mostly municipal councillors) by the
    party they last stood for in the 2017, 2021 or 2025 municipal elections.
    Match: same name and a birth year within one of the age-derived one, and
    only one such candidate; with no birth date on record, a name that only one
    candidate and one Finnish politician share."""
    entries = [e for year in fi_kuntavaalit.YEARS for e in fi_kuntavaalit.candidates(year)]  # oldest first
    by_name: dict[str, list[dict]] = {}
    for e in entries:
        by_name.setdefault(_name_key(f"{e['first_name']} {e['last_name']}"), []).append(e)
    with get_session() as session:
        people = session.execute(text(
            """SELECT p.id, p.full_name, p.birth_date FROM person p JOIN country c ON c.id = p.country_id
               WHERE c.iso2 = 'FI' AND NOT EXISTS (SELECT 1 FROM score s WHERE s.person_id = p.id)""")).all()
        parties = dict(session.execute(select(Party.wikidata_qid, Party.id)
                                       .where(Party.wikidata_qid.in_(list(fi_kuntavaalit.PARTIES.values())))).all())
        fi_names = [r[0] for r in session.execute(text(
            "SELECT p.full_name FROM person p JOIN country c ON c.id = p.country_id WHERE c.iso2 = 'FI'"))]
    name_count: dict[str, int] = {}
    for n in fi_names:
        name_count[_name_key(n)] = name_count.get(_name_key(n), 0) + 1
    found = {}
    for pid, name, born in people:
        key = _name_key(name)
        cands = by_name.get(key, [])
        if born:
            cands = [e for e in cands if abs(e["birth_year"] - born.year) <= 1]
        elif name_count.get(key, 0) != 1:
            continue
        # one person may stand in several years; they must all be the same person (same birth year +-1)
        if cands and max(e["birth_year"] for e in cands) - min(e["birth_year"] for e in cands) <= 2:
            party = parties.get(fi_kuntavaalit.PARTIES[cands[-1]["party"]])  # latest election
            if party:
                found[pid] = party
    placed = _apply_parties(found)
    print(f"fi kuntavaalit: {len(entries)} candidacies, {len(people)} unplaced Finns, {placed} placed")
    return placed


def run_genders() -> int:
    """Gender (Wikidata P21) for every politician, one country at a time. Safe to rerun."""
    total = 0
    with get_session() as session:
        for country in wikidata_world.fetch_countries():
            expected = wikidata_world.count_people(country["qid"])
            if not expected:
                continue
            try:
                genders = wikidata_world.fetch_genders(country["qid"], expected)
            except (httpx.HTTPError, RuntimeError) as e:
                print(f"genders: SKIPPED {country['name']}: {e}")
                continue
            items = list(genders.items())
            for start in range(0, len(items), 5000):
                chunk = items[start : start + 5000]
                session.execute(text(
                    "UPDATE person p SET gender = v.g FROM unnest(CAST(:q AS text[]), CAST(:g AS text[])) AS v(q, g) "
                    "WHERE p.wikidata_qid = v.q"), {"q": [q for q, _ in chunk], "g": [g for _, g in chunk]})
            session.commit()
            total += len(genders)
            print(f"genders: {country['name']}: {len(genders)} ({total} total)")
    return total


_VOTEVIEW_PARTY_ALIASES = {"Democrat": "Democratic Party", "Republican": "Republican Party"}


def run_fix_parties() -> dict[str, int]:
    """Parties from the parliaments' own records instead of Wikidata's dates
    (Wikidata gave Bernie Sanders "Liberty Union Party", Bradley Byrne
    "Democratic"). US Congress terms get the member's party in the Congress the
    term started in (Voteview); then everyone with parliament terms gets the
    party of their latest term, linked to its Wikidata party when one matches
    (no match, e.g. "Independent": no linked party). Changed people get their
    new party's placement. Safe to rerun."""
    import csv
    import io

    members = csv.DictReader(io.StringIO(httpx.get(
        "https://voteview.com/static/data/out/members/HSall_members.csv", timeout=300).text))
    names = {(r["congress"], r["chamber"], r["party_code"]): r["party_name"] for r in csv.DictReader(io.StringIO(httpx.get(
        "https://voteview.com/static/data/out/parties/HSall_parties.csv", timeout=300).text))}
    by_term: dict[tuple, str] = {}
    for r in members:
        if r["bioguide_id"] and r["chamber"] in ("House", "Senate"):
            name = names.get((r["congress"], r["chamber"], r["party_code"]))
            if name:
                by_term[(r["bioguide_id"], int(r["congress"]))] = _VOTEVIEW_PARTY_ALIASES.get(name, name)
    now = datetime.now(timezone.utc)
    with get_session() as session:
        party_ids = bulk_upsert_parties(session, set(by_term.values()), US_COUNTRY_ID)
        terms = session.execute(text(
            """SELECT t.id, t.start_date, p.source_ids->>'bioguide' AS bioguide FROM term t JOIN person p ON p.id = t.person_id
               WHERE t.body_id IN (:house, :senate) AND t.start_date IS NOT NULL AND p.source_ids ? 'bioguide'"""),
            {"house": uuid.UUID("00000000-0000-0000-0000-000000000002"), "senate": uuid.UUID("00000000-0000-0000-0000-000000000003")}).all()
        updates = []
        for term_id, start, bioguide in terms:
            congress = (start.year - 1789) // 2 + 1
            name = by_term.get((bioguide, congress)) or by_term.get((bioguide, congress - 1))
            if name:
                updates.append({"t": term_id, "party": party_ids[name]})
        if updates:
            session.execute(text("UPDATE term SET party_id = :party WHERE id = :t"), updates)
        session.commit()

        # everyone with parliament terms: the latest term's party, linked to Wikidata's
        changed = session.execute(text(
            """WITH cur AS (
                   SELECT DISTINCT ON (t.person_id) t.person_id, t.party_id FROM term t JOIN body b ON b.id = t.body_id
                   WHERE t.party_id IS NOT NULL AND b.level <> 'supranational'
                   ORDER BY t.person_id, t.end_date IS NULL DESC, t.start_date DESC NULLS LAST),
               members AS (SELECT party_id, count(*) n FROM person WHERE party_id IS NOT NULL GROUP BY party_id),
               match AS (
                   SELECT DISTINCT ON (plain.id) plain.id AS plain_id, wd.id AS wd_id
                   FROM party plain JOIN party wd ON wd.wikidata_qid IS NOT NULL AND wd.id <> plain.id
                    AND wd.country_id = plain.country_id
                    AND (lower(wd.name) IN (lower(plain.name), lower(plain.name || ' party')) OR lower(wd.short_name) = lower(plain.name))
                   LEFT JOIN members m ON m.party_id = wd.id
                   WHERE plain.wikidata_qid IS NULL ORDER BY plain.id, m.n DESC NULLS LAST),
               target AS (SELECT cur.person_id, CASE WHEN tp.wikidata_qid IS NOT NULL THEN tp.id ELSE match.wd_id END AS party_id
                          FROM cur JOIN party tp ON tp.id = cur.party_id LEFT JOIN match ON match.plain_id = cur.party_id)
               UPDATE person p SET party_id = target.party_id FROM target
               WHERE p.id = target.person_id AND p.party_id IS DISTINCT FROM target.party_id
               RETURNING p.id, p.party_id"""
        )).all()
        positions = {r.id: r for r in session.execute(select(Party.id, Party.position, Party.authority)
                                                       .where(Party.id.in_(list({pid for _, pid in changed if pid}))))}
        scores = [{"person_id": person, "axis_id": axis_id, "method": "estimate", "value": float(value),
                   "computed_at": now, "model_version": f"wikidata-estimate-{now:%Y-%m}"}
                  for person, party in changed if party in positions
                  for axis_id, value in ((LEFT_RIGHT, positions[party].position), (AUTHORITY, positions[party].authority))
                  if value is not None]
        for start in range(0, len(scores), 5000):
            insert_scores(session, scores[start : start + 5000])
        session.commit()
    print(f"fix parties: {len(updates)} US terms set from Voteview, {len(changed)} people's party changed")
    return {"us_terms": len(updates), "people": len(changed)}


def run_party_countries() -> int:
    """Files each Wikidata party under its real country (P17) instead of the
    country of the first politician seen in it (the Republican Party was under
    Brazil, the National Rally elsewhere), so name matching within a country works."""
    with get_session() as session:
        qids = [r[0] for r in session.execute(text("SELECT wikidata_qid FROM party WHERE wikidata_qid IS NOT NULL"))]
        iso_to_id = dict(session.execute(text("SELECT iso2, id FROM country")).all())
        rows = []
        for start in range(0, len(qids), 300):
            batch = " ".join(f"wd:{q}" for q in qids[start : start + 300])
            for p, iso in wikidata_world._query_tsv(
                f"SELECT ?p ?iso WHERE {{ VALUES ?p {{ {batch} }} ?p wdt:P17 ?c . ?c wdt:P297 ?iso }}"):
                cid = iso_to_id.get(_literal_or(iso).upper())
                if cid:
                    rows.append({"q": wikidata_world._iri_tail(p), "c": cid})
            time.sleep(1)
        seen: set = set()  # a party with several countries keeps the first
        rows = [r for r in rows if not (r["q"] in seen or seen.add(r["q"]))]
        session.execute(text("UPDATE party SET country_id = :c WHERE wikidata_qid = :q AND country_id <> :c"), rows)
        session.commit()
    print(f"party countries: {len(rows)} parties with a Wikidata country")
    return len(rows)


def _us_president_party() -> dict[int, str]:
    """{year: the sitting president's party, as US House terms write it}, from Voteview."""
    import csv
    import io

    names = {(r["congress"], r["party_code"]): r["party_name"] for r in csv.DictReader(io.StringIO(httpx.get(
        "https://voteview.com/static/data/out/parties/HSall_parties.csv", timeout=300).text)) if r["chamber"] == "President"}
    out = {}
    for r in csv.DictReader(io.StringIO(httpx.get(
            "https://voteview.com/static/data/out/members/HSall_members.csv", timeout=300).text)):
        if r["chamber"] == "President":
            name = names.get((r["congress"], r["party_code"]))
            first = 1789 + 2 * (int(r["congress"]) - 1)
            for year in (first, first + 1):
                out[year] = _VOTEVIEW_PARTY_ALIASES.get(name, name)
    return out


def run_insights() -> dict[str, int]:
    """Computes the home page charts and stores each as JSON in the insight table.
    Heads of government (Wikidata P6) decide which party is "government"."""
    import json

    from packages.api.routers import countries as countries_router
    from packages.scoring import insights

    leaders = {_literal_or(iso).upper(): wikidata_world._iri_tail(q) for iso, q in wikidata_world._query_tsv(
        'SELECT ?iso ?q WHERE { VALUES ?iso { "US" "BR" "GB" "CA" "DE" "FR" "ES" "SE" "NL" "IT" "CL" "AR" "AU" "MX" "PL" "CZ" "NO" "DK" "FI" "IE" "CH" "AT" "PT" "UA" } '
        '?c wdt:P297 ?iso ; wdt:P6 ?q }')}
    now = datetime.now(timezone.utc)
    with get_session() as session:
        charts = {"countries": insights.countries(session), "laws": insights.laws(session),
                  "government": insights.government(session, leaders), "gender": insights.gender(session),
                  "says_votes": insights.says_votes(session),
                  "countries_years": insights.countries_by_year(session), "laws_years": insights.laws_by_year(session),
                  "government_years": insights.government_by_year(session, _us_president_party()),
                  "gender_years": insights.gender_by_year(session), "changes": insights.changes(session),
                  "country_list": countries_router.country_rows(session)}
        for key, data in charts.items():
            session.execute(text(
                "INSERT INTO insight (key, data, computed_at) VALUES (:k, CAST(:d AS jsonb), :t) "
                "ON CONFLICT (key) DO UPDATE SET data = EXCLUDED.data, computed_at = EXCLUDED.computed_at"),
                {"k": key, "d": json.dumps(data), "t": now})
        session.commit()
    counts = {k: len(v) for k, v in charts.items()}
    print(f"insights: {counts}")
    return counts


_PHOTOS_DONE = Path(__file__).resolve().parents[2] / "photos_done.txt"


def _photo_chunk(people: list[tuple], langs: dict) -> int:
    """people: [(person_id, qid, country_id)] -> photos written."""
    links = wikipedia_bios.fetch_sitelinks([q for _, q, _ in people], {q: langs.get(c, []) for _, q, c in people})
    by_lang: dict[str, list[str]] = {}
    for lang, title in links.values():
        by_lang.setdefault(lang, []).append(title)
    images: dict[tuple, str] = {}
    for lang, titles in by_lang.items():
        try:
            images.update({(lang, t): u for t, u in wikipedia_bios.fetch_images(lang, titles).items()})
        except (RuntimeError, httpx.HTTPError):
            continue  # one odd edition doesn't sink the chunk
    rows = [{"p": pid, "u": images[links[q]]} for pid, q, _ in people if q in links and links[q] in images]
    with get_session() as session:
        if rows:
            session.execute(text("UPDATE person SET photo_url = :u WHERE id = :p AND photo_url IS NULL"), rows)
        session.commit()
    with _PHOTOS_DONE.open("a") as f:
        f.write("".join(f"{q}\n" for _, q, _ in people))
    return len(rows)


def run_photos() -> int:
    """A photo for everyone without one: the lead image of their Wikipedia
    article (their own country's language first). Resumable via photos_done.txt."""
    rows = wikidata_world._query_tsv("SELECT ?iso ?code WHERE { ?c wdt:P297 ?iso ; wdt:P37 ?l . ?l wdt:P424 ?code }")
    by_iso: dict[str, list[str]] = {}
    for iso, code in rows:
        by_iso.setdefault(_literal_or(iso).upper(), []).append(_literal_or(code))
    done = set(_PHOTOS_DONE.read_text().split()) if _PHOTOS_DONE.exists() else set()
    with get_session() as session:
        langs = {cid: by_iso[iso] for iso, cid in session.execute(text("SELECT iso2, id FROM country")) if iso in by_iso}
        people = [tuple(r) for r in session.execute(text(
            "SELECT id, wikidata_qid, country_id FROM person WHERE photo_url IS NULL AND wikidata_qid IS NOT NULL"))
            if r[1] not in done]
    print(f"photos: {len(people)} people without a photo")
    chunks = [people[i : i + 1000] for i in range(0, len(people), 1000)]
    found = 0
    with ThreadPoolExecutor(max_workers=12) as pool:
        for n, future in enumerate(as_completed(pool.submit(_photo_chunk, c, langs) for c in chunks), 1):
            try:
                found += future.result()
            except Exception as e:  # noqa: BLE001 -- one bad chunk must not stop the rest; it stays undone
                print(f"photos: chunk failed: {str(e)[:200]}")
            if n % 10 == 0:
                print(f"photos: [{n}/{len(chunks)}] {found} found")
    return found


def run_nokken_poole() -> int:
    """Per-Congress left/right for every member (Voteview's Nokken-Poole scores,
    estimated from each Congress's votes alone, so they show change over a
    career; DW-NOMINATE is one score per career). Stored as method "votes-period"
    so today's placement keeps using DW-NOMINATE; profiles use these for the
    time slider. Safe to rerun (replaces the previous import)."""
    import csv
    import io

    now = datetime.now(timezone.utc)
    with get_session() as session:
        ids = all_person_ids_by_bioguide(session)
        rows = []
        for r in csv.DictReader(io.StringIO(httpx.get(
                "https://voteview.com/static/data/out/members/HSall_members.csv", timeout=300).text)):
            pid = ids.get(r["bioguide_id"])
            if pid and r["nokken_poole_dim1"] and r["chamber"] in ("House", "Senate"):
                rows.append({"person_id": pid, "axis_id": NOMINATE_DIM1, "method": "votes-period",
                             "value": float(r["nokken_poole_dim1"]), "computed_at": now,
                             "model_version": f"voteview-nokken-poole-{r['congress']}"})
        session.execute(text("DELETE FROM score WHERE method = 'votes-period' AND model_version LIKE 'voteview-nokken-poole-%'"))
        for start in range(0, len(rows), 5000):
            insert_scores(session, rows[start : start + 5000])
        session.commit()
    print(f"nokken-poole: {len(rows)} member-Congress scores")
    return len(rows)


_BR_BILLS_DONE = Path(__file__).resolve().parents[2] / "br_bills_done.txt"


def run_br_bills() -> int:
    """Bills in Brazil's Chamber since 2003 (PL, PLP, PEC) and who wrote them,
    linked to deputies through their Chamber ID. Resumable per year
    (br_bills_done.txt); the current year always reruns."""
    done = set(_BR_BILLS_DONE.read_text().split()) if _BR_BILLS_DONE.exists() else set()
    this_year = date.today().year
    total = 0
    with get_session() as session:
        deputies = dict(session.execute(text(
            "SELECT source_ids->>'camara', id FROM person WHERE source_ids ? 'camara'")).all())
        for year in range(br_bills.FIRST_YEAR, this_year + 1):
            if str(year) in done and year != this_year:
                continue
            bills, authors = br_bills.fetch_year(year)
            ids: dict[str, uuid.UUID] = {}
            for start in range(0, len(bills), 1000):
                chunk = bills[start : start + 1000]
                ids.update(bulk_upsert_bills(session, [
                    CanonicalBill(external_id=b["external_id"], chamber="BR Chamber", title=b["title"][:2000],
                                  summary=b["summary"], introduced_date=b["introduced_date"], enacted_date=b["enacted_date"],
                                  status=b["status"], full_text_url=b["url"], source_ids={"camara": b["camara_id"]})
                    for b in chunk
                ]))
            by_camara = {b["camara_id"]: ids[b["external_id"]] for b in bills if b["external_id"] in ids}
            links = list({(by_camara[a["camara_id"]], deputies[a["deputy_id"]], a["kind"]): {
                "bill_id": by_camara[a["camara_id"]], "person_id": deputies[a["deputy_id"]], "kind": a["kind"]}
                for a in authors if a["camara_id"] in by_camara and a["deputy_id"] in deputies}.values())
            for start in range(0, len(links), 5000):
                bulk_insert_sponsorships(session, links[start : start + 5000])
            session.commit()
            with _BR_BILLS_DONE.open("a") as f:
                f.write(f"{year}\n")
            total += len(bills)
            print(f"br bills: {year}: {len(bills)} bills, {len(links)} author links, "
                  f"{sum(1 for b in bills if b['enacted_date'])} became law")
    return total


def run_link_parties() -> int:
    """People with no Wikidata party but a party on their term record (Voteview,
    Open States, Brazil's Chamber name parties as plain text): link them to the
    Wikidata party of the same country whose name or short name matches
    ("PT", "Democratic Party"; the one with most members on a tie), then give
    them that party's placement where they have none. Safe to rerun."""
    now = datetime.now(timezone.utc)
    with get_session() as session:
        linked = session.execute(text(
            """WITH cur AS (
                   SELECT DISTINCT ON (t.person_id) t.person_id, t.party_id FROM term t
                   ORDER BY t.person_id, t.end_date IS NULL DESC, t.start_date DESC NULLS LAST
               ),
               members AS (SELECT party_id, count(*) AS n FROM person WHERE party_id IS NOT NULL GROUP BY party_id),
               match AS (
                   SELECT DISTINCT ON (plain.id) plain.id AS plain_id, wd.id AS wd_id
                   FROM party plain JOIN party wd
                     ON wd.country_id = plain.country_id AND wd.wikidata_qid IS NOT NULL
                    AND (lower(wd.name) = lower(plain.name) OR lower(wd.short_name) = lower(plain.name))
                   LEFT JOIN members m ON m.party_id = wd.id
                   WHERE plain.wikidata_qid IS NULL
                   ORDER BY plain.id, m.n DESC NULLS LAST
               )
               UPDATE person p SET party_id = match.wd_id
               FROM cur JOIN match ON match.plain_id = cur.party_id
               WHERE p.id = cur.person_id AND p.party_id IS NULL
               RETURNING p.id"""
        )).scalars().all()
        rows = []
        for axis_id, column in ((LEFT_RIGHT, "position"), (AUTHORITY, "authority")):
            for person, value in session.execute(text(
                f"""SELECT p.id, pa.{column} FROM person p JOIN party pa ON pa.id = p.party_id
                    WHERE p.id = ANY(:ids) AND pa.{column} IS NOT NULL
                      AND NOT EXISTS (SELECT 1 FROM score s WHERE s.person_id = p.id AND s.axis_id = :axis AND s.method = 'estimate')"""
            ), {"ids": linked, "axis": axis_id}):
                rows.append({"person_id": person, "axis_id": axis_id, "method": "estimate", "value": float(value),
                             "computed_at": now, "model_version": f"wikidata-estimate-{now:%Y-%m}"})
        insert_scores(session, rows)
        session.commit()
    print(f"link parties: {len(linked)} people linked, {len(rows)} placements added")
    return len(linked)


def run_executive_actions() -> int:
    """US executive orders and proclamations since 1994, each filed under the
    president whose term covers its signing date. Safe to rerun."""
    total = 0
    with get_session() as session:
        terms = session.execute(
            select(Term.person_id, Term.start_date, Term.end_date)
            .where(Term.role == "head_of_state", Term.start_date.isnot(None), Term.body_id == US_EXECUTIVE_ID)
        ).all()
        for year in range(us_federal_register.FIRST_YEAR, date.today().year + 1):
            rows = []
            for a in us_federal_register.fetch_year(year):
                person = next((t.person_id for t in terms
                               if t.start_date <= a["signing_date"] <= (t.end_date or date.today())), None)
                if person:
                    rows.append({**a, "id": uuid.uuid4(), "person_id": person})
            if rows:
                session.execute(text(
                    "INSERT INTO executive_action (id, person_id, kind, number, title, signing_date, url, source_id) "
                    "VALUES (:id, :person_id, :kind, :number, :title, :signing_date, :url, :source_id) "
                    "ON CONFLICT (source_id) DO NOTHING"
                ), rows)
                session.commit()
            total += len(rows)
            print(f"executive actions: {year}: {len(rows)}")
    return total


_VOTE_TEXT = "coalesce(e.description, e.question)"


def run_code_votes() -> int:
    """Codes every not-yet-coded roll-call text and enacted law title for
    what a YES means for government control (Claude, 8 requests in flight).
    Resumable: codes are stored per text as each batch returns."""
    with get_session() as session:
        texts = [r[0] for r in session.execute(text(
            f"""SELECT t FROM (SELECT DISTINCT {_VOTE_TEXT} AS t FROM vote_event e
                               UNION SELECT DISTINCT title FROM bill WHERE enacted_date IS NOT NULL
                               UNION SELECT DISTINCT title FROM executive_action) x
                WHERE t IS NOT NULL AND NOT EXISTS (  -- NOT IN against 140k codes degrades to a nested scan
                    SELECT 1 FROM text_coding c WHERE c.text_md5 = md5(x.t) AND c.model_version = :mv)"""
        ), {"mv": coding.MODEL_VERSION})]
    print(f"coding: {len(texts)} texts to code")
    batches = [texts[i : i + coding.BATCH] for i in range(0, len(texts), coding.BATCH)]
    done = 0
    with httpx.Client() as client, ThreadPoolExecutor(max_workers=8) as pool, get_session() as session:
        def work(batch: list[str]) -> tuple[list[str], dict]:
            for attempt in range(5):
                try:
                    return batch, coding.code_batch(batch, client)
                except coding.ClaudeLimit as e:  # out of quota: leave the rest for the next run
                    print(f"coding: Claude limit, batch left for later: {e}")
                    return batch, {}
                except (httpx.HTTPStatusError, RuntimeError, subprocess.TimeoutExpired) as e:
                    if isinstance(e, httpx.HTTPStatusError) and e.response.status_code not in (429, 500, 529):
                        raise
                    if attempt == 4:  # give up on this batch; it's retried on the next run
                        print(f"coding: batch skipped: {e}")
                        return batch, {}
                    time.sleep(20 * 2**attempt)  # rate limited / overloaded / usage limit
            return batch, {}

        for future in as_completed(pool.submit(work, b) for b in batches):
            batch, codes = future.result()
            now = datetime.now(timezone.utc)
            rows = [{"t": batch[i], "a": a, "m": coding.MODEL_VERSION, "at": now} for i, a in codes.items()]
            if rows:
                session.execute(text(  # a newer model version replaces the old code
                    "INSERT INTO text_coding VALUES (md5(:t), :a, :m, :at) ON CONFLICT (text_md5) DO UPDATE "
                    "SET authority = EXCLUDED.authority, model_version = EXCLUDED.model_version, coded_at = EXCLUDED.coded_at"
                ), rows)
                session.commit()
            done += len(rows)
            if done % 2000 < len(rows):
                print(f"coding: {done}/{len(texts)}")
    return done


_EVIDENCE_WEIGHT = 20  # votes needed before they outweigh the Wikidata estimate


def run_authority_scores() -> int:
    """Libertarian/authoritarian from what people did, by position.
    Legislators: on each coded roll call, how far their vote sits from the
    chamber's average vote, times the code (a YES that 98 of 100 also cast says
    little; one of two NOs says a lot). Raw YES/NO averages cancel out, since
    nearly everyone votes for most bills that pass. US presidents: their own
    executive orders and proclamations, plus laws enacted in their terms at a
    quarter of the weight (Congress wrote those), compared with other presidents.
    Each group (a chamber, or presidents) is standardized so that 2.5 standard
    deviations reach the end of the axis, then blended with the Wikidata
    estimate: (n * votes + 20 * estimate) / (n + 20); with no estimate, at
    least 10 coded votes are needed.
    """
    now = datetime.now(timezone.utc)
    with get_session() as session:
        evidence = session.execute(text(
            f"""WITH coded AS MATERIALIZED (
                    SELECT e.id, e.body_id, c.authority::float AS a FROM vote_event e
                    JOIN text_coding c ON c.text_md5 = md5({_VOTE_TEXT}) WHERE c.authority IS NOT NULL AND c.authority <> 0
                ),
                casts AS MATERIALIZED (
                    SELECT vc.person_id, c.id, c.body_id, c.a, CASE vc.option WHEN 'yes' THEN 1.0 ELSE -1.0 END AS v
                    FROM vote_cast vc JOIN coded c ON c.id = vc.vote_event_id WHERE vc.option IN ('yes', 'no')
                ),
                floor AS (SELECT id, avg(v) AS m FROM casts GROUP BY id),
                votes AS (
                    SELECT c.person_id, c.body_id::text AS grp, c.a * (c.v - f.m) AS x, 1.0 AS w FROM casts c JOIN floor f ON f.id = c.id
                ),
                signed AS (
                    -- laws they signed: Congress wrote them, so a quarter of the weight of their own orders
                    SELECT t.person_id, 'president' AS grp, c.authority::float AS x, 0.25 AS w FROM term t
                    JOIN bill b ON b.enacted_date BETWEEN t.start_date AND coalesce(t.end_date, current_date)
                    JOIN text_coding c ON c.text_md5 = md5(b.title)
                    WHERE t.role = 'head_of_state' AND t.start_date IS NOT NULL AND c.authority IS NOT NULL AND c.authority <> 0
                    UNION ALL  -- their own executive orders and proclamations
                    SELECT x.person_id, 'president', c.authority::float, 1.0 FROM executive_action x
                    JOIN text_coding c ON c.text_md5 = md5(x.title) WHERE c.authority IS NOT NULL AND c.authority <> 0
                )
                SELECT person_id, grp, sum(x * w) / sum(w), round(sum(w))::int FROM (SELECT * FROM votes UNION ALL SELECT * FROM signed) u
                GROUP BY person_id, grp"""
        )).all()
        # standardize within each group, then combine a person's groups weighted by evidence
        by_group: dict[str, list] = {}
        for person, grp, raw, n in evidence:
            by_group.setdefault(grp, []).append((person, float(raw), n))
        totals: dict = {}
        scale: dict[str, list[float]] = {}  # group -> [mean, sd], reused for per-year scores on profiles
        for group, members in by_group.items():
            solid = [raw for _, raw, n in members if n >= 20] or [raw for _, raw, _ in members]
            mean = sum(solid) / len(solid)
            sd = (sum((r - mean) ** 2 for r in solid) / max(len(solid) - 1, 1)) ** 0.5 or 1.0
            scale[group] = [mean, sd]
            for person, raw, n in members:
                z = max(-1.0, min(1.0, (raw - mean) / (2.5 * sd)))
                t = totals.setdefault(person, [0.0, 0])
                t[0] += z * n
                t[1] += n
        estimates = dict(session.execute(
            select(Score.person_id, Score.value)
            .where(Score.axis_id == AUTHORITY, Score.method == "estimate")
            .order_by(Score.computed_at)  # latest wins in the dict
        ).all())
        rows = []
        for person, (weighted, n) in totals.items():
            est = estimates.get(person)
            if est is None and n < 10:
                continue
            votes_value = weighted / n
            value = (n * votes_value + _EVIDENCE_WEIGHT * float(est)) / (n + _EVIDENCE_WEIGHT) if est is not None else votes_value
            rows.append({"person_id": person, "axis_id": AUTHORITY, "method": "combined", "value": value,
                         "n_evidence": n, "computed_at": now, "model_version": f"votes+wikidata-{now:%Y-%m}"})
        for start in range(0, len(rows), 5000):
            insert_scores(session, rows[start : start + 5000])
        session.execute(text(
            "INSERT INTO insight (key, data, computed_at) VALUES ('authority_scale', CAST(:d AS jsonb), :t) "
            "ON CONFLICT (key) DO UPDATE SET data = EXCLUDED.data, computed_at = EXCLUDED.computed_at"),
            {"d": json.dumps(scale), "t": now})
        session.commit()
    return len(rows)


LEFT_RIGHT = uuid.UUID("00000000-0000-0000-0000-000000000105")
AUTHORITY = uuid.UUID("00000000-0000-0000-0000-000000000106")
_AFFILIATIONS_DONE = Path(__file__).resolve().parents[2] / "affiliations_done.txt"


def run_affiliations() -> int:
    """Party, office and an estimated compass placement for every politician:
    left/right from their party (members' votes, else its alignment, else its
    ideologies) or their own ideologies; libertarian/authoritarian from the
    same ideologies. Vote-based scores still take precedence on the page.
    Resumable: countries in affiliations_done.txt are skipped.
    """
    done = set(_AFFILIATIONS_DONE.read_text().split()) if _AFFILIATIONS_DONE.exists() else set()
    countries = [c for c in wikidata_world.fetch_countries() if c["iso2"] not in done]
    countries.sort(key=lambda c: {"US": 0, "BR": 1}.get(c["iso2"], 2))  # the countries with vote data first
    now = datetime.now(timezone.utc)
    model = f"wikidata-estimate-{now:%Y-%m}"
    placed = 0
    with get_session() as session:
        iso_to_id = dict(session.execute(text("SELECT iso2, id FROM country")).all())
        for i, country in enumerate(countries, 1):
            country_id = iso_to_id.get(country["iso2"])
            expected = wikidata_world.count_people(country["qid"]) if country_id else 0
            if not expected:
                continue
            try:
                aff = wikidata_affiliations.fetch_affiliations(country["qid"], expected)
                parties = wikidata_affiliations.fetch_parties(sorted({a["party"] for a in aff.values() if a["party"]}))
            except (httpx.HTTPError, RuntimeError) as e:  # not marked done: the next run retries it
                print(f"affiliations: SKIPPED {country['name']}: {e}")
                continue
            party_ids = upsert_wikidata_parties(session, parties, country_id)
            set_person_affiliations(session, [(q, party_ids.get(a["party"]), a["office"]) for q, a in aff.items()])
            refine_party_positions_from_votes(session, list(party_ids.values()), [NOMINATE_DIM1, ROLL_CALL_DIM1])

            party_pos = {
                r.id: (r.position, r.authority)
                for r in session.execute(select(Party.id, Party.position, Party.authority).where(Party.id.in_(list(party_ids.values()))))
            }
            person_ids = dict(
                # one array parameter: the US alone has 100k+ IDs, past Postgres's 65k bind limit
                session.execute(text("SELECT wikidata_qid, id FROM person WHERE wikidata_qid = ANY(:q)"), {"q": list(aff)}).all()
            )
            rows = []
            for qid, a in aff.items():
                if qid not in person_ids:
                    continue
                own_lr, own_auth, _ = wikidata_affiliations.position(a["ideologies"])
                p_lr, p_auth = party_pos.get(party_ids.get(a["party"]), (None, None))
                # their own recorded ideologies first (more specific), then their party's
                for axis_id, value in ((LEFT_RIGHT, own_lr if own_lr is not None else p_lr),
                                       (AUTHORITY, own_auth if own_auth is not None else p_auth)):
                    if value is not None:
                        rows.append({"person_id": person_ids[qid], "axis_id": axis_id, "method": "estimate",
                                     "value": float(value), "computed_at": now, "model_version": model})
            insert_scores(session, rows)
            session.commit()
            with _AFFILIATIONS_DONE.open("a") as f:
                f.write(country["iso2"] + "\n")
            n = len({r["person_id"] for r in rows})
            placed += n
            print(f"affiliations: [{i}/{len(countries)}] {country['name']}: {len(aff)} people, "
                  f"{len(parties)} parties, {n} placed ({placed} total)")
    return placed


def run_merge_duplicates() -> dict[str, int]:
    """Folds people created from a source without Wikidata IDs (Brazil's Chamber,
    Open States) into their Wikidata twin, using the import's own rule: same
    name and birth date, or a unique name when a birth date is missing. Also
    fixes ALL-CAPS names from the Chamber. Safe to rerun.
    """
    merged: dict[str, int] = {}
    with get_session() as session:
        # exact first: the source's own ID recorded on Wikidata (Lula's Chamber
        # record has a different birth date, so the name rule rightly refuses it)
        n = 0
        rows = wikidata_world._query_tsv("SELECT ?p ?id WHERE { ?p wdt:P7480 ?id }")  # Brazilian Chamber deputy ID
        qid_by_camara = {_literal_or(i): wikidata_world._iri_tail(p) for p, i in rows}
        src = Person.source_ids["camara"].astext
        dups = session.execute(select(Person.id, src).where(src.isnot(None), Person.wikidata_qid.is_(None))).all()
        targets = dict(session.execute(
            text("SELECT wikidata_qid, id FROM person WHERE wikidata_qid = ANY(:q)"),
            {"q": [qid_by_camara[c] for _, c in dups if c in qid_by_camara]},
        ).all())
        for dup_id, camara_id in dups:
            target = targets.pop(qid_by_camara.get(camara_id), None)  # pop: one record per person
            if target:
                merge_people(session, dup_id, target)
                n += 1
        session.commit()
        merged["camara-by-id"] = n

        # Senate records (no birth dates, no Wikidata property): merge into the one
        # Wikidata person who held a Senate seat (Q18964326) under that name, in
        # Portuguese, English or any alias; namesakes among senators are skipped
        rows = wikidata_world._query_tsv(
            """SELECT ?p ?name WHERE { ?p p:P39/ps:P39 wd:Q18964326 .
               { ?p rdfs:label ?name } UNION { ?p skos:altLabel ?name } FILTER(LANG(?name) IN ("pt", "en", "mul")) }""")
        senators: dict[str, set] = {}
        for p, name in rows:
            senators.setdefault(_name_key(_literal_or(name)), set()).add(wikidata_world._iri_tail(p))
        src = Person.source_ids["senado"].astext
        dups = session.execute(select(Person.id, Person.full_name).where(src.isnot(None), Person.wikidata_qid.is_(None))).all()
        qids = {next(iter(senators[_name_key(n)])) for _, n in dups if len(senators.get(_name_key(n), ())) == 1}
        targets = dict(session.execute(text("SELECT wikidata_qid, id FROM person WHERE wikidata_qid = ANY(:q)"),
                                       {"q": list(qids)}).all())
        n = 0
        for dup_id, name in dups:
            match = senators.get(_name_key(name), set())
            target = targets.pop(next(iter(match)), None) if len(match) == 1 else None  # pop: one record per person
            if target:
                merge_people(session, dup_id, target)
                n += 1
        session.commit()
        merged["senado-by-seat"] = n

        for source, iso2 in (("camara", "BR"), ("openstates", "US")):
            country_id = session.execute(text("SELECT id FROM country WHERE iso2 = :c"), {"c": iso2}).scalar_one()
            src = Person.source_ids[source].astext
            dups = session.execute(
                select(Person.id, Person.full_name, Person.birth_date).where(
                    Person.country_id == country_id, src.isnot(None), Person.wikidata_qid.is_(None)
                )
            ).all()
            by_name: dict[str, list] = {}
            for r in session.execute(
                select(Person.id, Person.full_name, Person.birth_date).where(Person.country_id == country_id, src.is_(None))
            ).all():
                by_name.setdefault(_name_key(r.full_name), []).append((r.id, r.birth_date))

            used: set = set()  # never fold two records into one person
            n = 0
            for dup in dups:
                if source == "camara" and dup.full_name.isupper():
                    session.execute(update(Person).where(Person.id == dup.id).values(full_name=br_camara.tidy_name(dup.full_name)))
                target = _match_by_name(
                    by_name.get(_name_key(dup.full_name), []), dup.birth_date, allow_missing_date=source != "openstates"
                )
                if target is None or target in used:
                    continue
                used.add(target)
                merge_people(session, dup.id, target)
                n += 1
            session.commit()
            merged[source] = n
    return merged


def run_state_legislators() -> int:
    """Every current US state legislator (Open States bulk files).
    shortcut: Open States lists current members only, so someone who leaves
    office keeps an open-ended term here; close terms of people missing from a
    run once this runs on a schedule.
    """
    people = us_openstates.fetch_people()
    with get_session() as session:
        body_ids = upsert_bodies(session, {p["body_name"] for p in people}, US_COUNTRY_ID, "state")
        party_ids = bulk_upsert_parties(session, {p["party_name"] for p in people if p["party_name"]}, US_COUNTRY_ID)
        person_ids = bulk_upsert_people_by_source(session, people, US_COUNTRY_ID, "openstates")
        session.commit()
        terms = [
            {
                "person_id": person_ids[p["source_id"]],
                "body_id": body_ids[p["body_name"]],
                "party_id": party_ids.get(p["party_name"]) if p["party_name"] else None,
                "district": p["district"],
                "start_date": None,
                "end_date": None,
            }
            for p in people
        ]
        for start in range(0, len(terms), 1000):
            bulk_upsert_terms(session, terms[start : start + 1000])
            session.commit()
    return len(people)


# parliament records with no Wikidata match yet: (source key, seat on Wikidata, language of the aliases)
_SEATS = [("congreso", "Q18171345", "es"), ("senado", "Q18964326", "pt"), ("camara", "Q20058725", "pt"),
          ("assemblee", "Q3044918", "fr"), ("cacommons", "Q15964890", "fr"), ("ep", "Q27169", "en"),
          ("tweedekamer", "Q18887908", "nl"), ("clcamara", "Q18067639", "es"), ("hcdn", "Q18229570", "es"),
          ("aureps", "Q18912794", "en"), ("mxdiputados", "Q18534310", "es"), ("sejm", "Q19269361", "pl"),
          ("psp", "Q19803234", "cs"), ("folketing", "Q12311817", "da"), ("eduskunta", "Q17592486", "fi"),
          ("oireachtas", "Q654291", "en"), ("assembleiapt", "Q19953703", "pt"), ("parlat", "Q17535155", "de")]


def run_match_seats() -> dict[str, int]:
    """Links parliament records that came in by name only (Spain's two surnames,
    Brazil's parliamentary names) to their Wikidata person among everyone who
    held that seat. If that person is already here, the two records are merged;
    otherwise the record gets the Wikidata ID (and later a photo and bio).
    Unclear matches are left alone. Safe to rerun."""
    out = {}
    with get_session() as session:
        for source, seat, lang in _SEATS:
            people = [(r[0], r[1], r[2].isoformat() if r[2] else None) for r in session.execute(text(
                f"SELECT id, full_name, birth_date FROM person WHERE source_ids ? '{source}' AND wikidata_qid IS NULL"))]
            if not people:
                continue
            matches = wikidata_lookup.match_people(people, wikidata_lookup.fetch_holders(seat, lang))
            existing = {r[0]: (r[1], r[2]) for r in session.execute(text(
                f"SELECT wikidata_qid, id, source_ids ? '{source}' FROM person WHERE wikidata_qid = ANY(:q)"), {"q": list(matches.values())})}
            merged = linked = 0
            for pid, qid in matches.items():
                if qid not in existing:
                    session.execute(text("UPDATE person SET wikidata_qid = :q WHERE id = :p"), {"q": qid, "p": pid})
                    linked += 1
                elif not existing[qid][1]:  # a target with its own record from this parliament is someone else
                    merge_people(session, pid, existing[qid][0])
                    merged += 1
            session.commit()
            out[source] = {"merged": merged, "linked": linked, "left": len(people) - merged - linked}
            print(f"match seats: {source}: {out[source]}")
    return out


_REPORTS = Path(__file__).resolve().parents[2] / "reports"


def run_suggestions() -> str:
    """Monthly: looks up every new reader suggestion on Wikidata, then writes the
    review report (reports/review-YYYY-MM-DD.md, with open error reports). Nobody is added here;
    see run_suggestions_approve."""
    countries = {c["qid"]: (c["iso2"], c["name"]) for c in wikidata_world.fetch_countries()}
    with get_session() as session:
        # the privacy page promises reader submissions are gone after 12 months at the latest
        for table in ("report", "suggestion"):
            session.execute(text(f"DELETE FROM {table} WHERE created_at < now() - interval '12 months'"))
        session.commit()
        groups = session.execute(text(
            "SELECT lower(name) AS key, coalesce(lower(country), '') AS ckey, min(name) AS name, min(country) AS country, "
            "min(link) AS link FROM suggestion WHERE status = 'pending' GROUP BY 1, 2")).all()
        for g in groups:
            qid = wikidata_lookup.qid_from_link(g.link)
            candidates = wikidata_lookup.describe([qid] if qid else wikidata_lookup.search_humans(g.name))
            listed = {r[0] for r in session.execute(text("SELECT wikidata_qid FROM person WHERE wikidata_qid = ANY(:q)"),
                                                    {"q": [c["qid"] for c in candidates]})}
            status, chosen = wikidata_lookup.classify(g.country, candidates, countries, listed)
            for c in candidates:  # country names for the report
                c["countries"] = [countries.get(q, (q, q))[1] for q in c["countries"]]
            session.execute(text(
                "UPDATE suggestion SET status = :s, wikidata_qid = :q, candidates = CAST(:c AS json), checked_at = now(), "
                "person_id = (SELECT id FROM person WHERE wikidata_qid = :q) "
                "WHERE status = 'pending' AND lower(name) = :k AND coalesce(lower(country), '') = :ck"),
                {"s": status, "q": chosen["qid"] if chosen else None, "c": json.dumps(candidates), "k": g.key, "ck": g.ckey})
            session.commit()
            time.sleep(1)  # Wikidata etiquette
        print(f"suggestions: {len(groups)} new names checked")
        return _write_suggestion_report(session)


def _write_suggestion_report(session) -> str:
    # awaiting a decision (any month), plus everything checked in the last 31 days
    rows = session.execute(text(
        "SELECT coalesce(wikidata_qid, lower(name)) AS key, status, min(name) AS name, min(country) AS country, "
        "min(id::text) AS id, count(DISTINCT ip_hash) AS senders, min(created_at)::date AS first, "
        "min(link) AS link, string_agg(DISTINCT note, ' | ') AS notes, (array_agg(candidates::text))[1] AS candidates "
        "FROM suggestion WHERE status IN ('found', 'ambiguous', 'office_holder') OR checked_at > now() - interval '31 days' "
        "GROUP BY 1, 2 ORDER BY count(DISTINCT ip_hash) DESC, min(name)")).all()
    sections = [
        ("found", "Ready to approve: a real politician on Wikidata, not on Polimap yet"),
        ("ambiguous", "Ambiguous: several politicians match, pick one by its Wikidata link"),
        ("office_holder", "Holds an office on Wikidata but isn't listed as a politician: check the office is political"),
        ("listed", "Already on Polimap"),
        ("not_politician", "A real person, but not a politician on Wikidata"),
        ("not_found", "Not found on Wikidata"),
        ("approved", "Approved"), ("rejected", "Rejected"),
    ]
    today = date.today().isoformat()
    lines = [f"# Monthly review: {today}", "", "Readers' suggested politicians and error reports.", "",
             "Approve: `python -m packages.ingest.flows suggestions-approve <id> ...` (an ambiguous one: `<id>=<QID>`)  ",
             "Reject: `python -m packages.ingest.flows suggestions-reject <id> ...`", ""]
    for status, title in sections:
        group = [r for r in rows if r.status == status]
        if not group:
            continue
        lines += [f"## {title} ({len(group)})", ""]
        for r in group:
            lines.append(f"- **{r.name}**{f' ({r.country})' if r.country else ''}: `{r.id[:8]}`, "
                         f"{r.senders} sender{'s' if r.senders != 1 else ''}, since {r.first}")
            if r.link:
                lines.append(f"  - link given: {r.link}")
            if r.notes:
                lines.append(f"  - note: {r.notes[:300]}")
            candidates = json.loads(r.candidates or "[]")
            if status in ("found", "listed"):
                candidates = [c for c in candidates if c["qid"] == r.key]
            elif status in ("ambiguous", "office_holder"):
                candidates = [c for c in candidates if c["human"] and (c["politician"] or status == "office_holder" and c["office"])]
            else:
                candidates = candidates[:3] if status == "not_politician" else []
            for c in candidates:
                lines.append(f"  - [{c['label']}](https://www.wikidata.org/wiki/{c['qid']}) {c['qid']}: {c.get('description') or ''}"
                             f"{'; born ' + c['birth'] if c.get('birth') else ''}"
                             f"{'; ' + ', '.join(c['countries']) if c['countries'] else ''}"
                             f"{'; held: ' + ', '.join(c['positions']) if c['positions'] else ''}")
        lines.append("")
    # readers' error reports still open, oldest first
    reports = session.execute(text(
        "SELECT r.id::text AS id, r.created_at::date AS day, r.page, r.message, r.contact, p.full_name, p.id::text AS pid "
        "FROM report r LEFT JOIN person p ON p.id = r.person_id WHERE r.status = 'open' ORDER BY r.created_at")).all()
    if reports:
        lines += [f"## Error reports, open ({len(reports)})", "",
                  "Close: `python -m packages.ingest.flows report-fixed <id> ...` or `report-rejected <id> ...`", ""]
        for r in reports:
            about = f"{r.full_name} (`/politicians/{r.pid}`)" if r.full_name else (r.page or "the site")
            lines.append(f"- `{r.id[:8]}` {r.day}, about {about}{f', reply to {r.contact}' if r.contact else ''}")
            lines.append(f"  > {' '.join(r.message.split())[:600]}")
        lines.append("")
    _REPORTS.mkdir(exist_ok=True)
    path = _REPORTS / f"review-{today}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    counts = {s: sum(r.status == s for r in rows) for s, _ in sections}
    print(f"suggestions: report written to {path}: " + ", ".join(f"{n} {s}" for s, n in counts.items() if n)
          + f"; {len(reports)} open error reports")
    return str(path)


def _suggestion_targets(session, args: list[str]) -> list[tuple[str, str | None]]:
    """['3f2a9c1d', '77ab01ce=Q123'] -> [(full id, chosen QID or None)]; unknown prefixes are reported."""
    out = []
    for arg in args:
        prefix, _, qid = arg.partition("=")
        ids = [r[0] for r in session.execute(text("SELECT id::text FROM suggestion WHERE id::text LIKE :p"), {"p": prefix + "%"})]
        if len(ids) != 1:
            print(f"suggestions: {prefix}: {'no' if not ids else 'more than one'} suggestion with that id, skipped")
            continue
        out.append((ids[0], qid.upper() or None))
    return out


def run_suggestions_approve() -> int:
    """Adds approved suggestions as people (with every other suggestion of the
    same person), with photo and gender from Wikidata, then places them from
    their Wikipedia article like everyone else without votes."""
    added = []
    countries: dict = {}
    with get_session() as session:
        for sid, qid in _suggestion_targets(session, sys.argv[2:]):
            row = session.execute(text("SELECT name, status, wikidata_qid FROM suggestion WHERE id = :i"), {"i": sid}).one()
            qid = qid or row.wikidata_qid
            if not qid:
                print(f"suggestions: {row.name}: no Wikidata match to add ({row.status}); give one as <id>=<QID>")
                continue
            [c] = wikidata_lookup.describe([qid]) or [None]
            if not c or not (c["human"] and (c["politician"] or c["office"])):
                print(f"suggestions: {row.name}: {qid} is not a politician or office holder on Wikidata, skipped")
                continue
            countries = countries or {cq["qid"]: cq for cq in wikidata_world.fetch_countries()}
            iso =next(((countries[q]["iso2"], countries[q]["name"]) for q in c["countries"] if q in countries), None)
            country_id = upsert_countries(session, [iso])[iso[0]] if iso else None
            birth = date.fromisoformat(c["birth"]) if c["birth"] and c["birth"][:4] != "0000" and c["birth"][5:7] != "00" else None
            person_id = bulk_upsert_persons(session, [CanonicalPerson(full_name=c["label"] or row.name, wikidata_qid=qid,
                                                                      birth_date=birth, photo_url=c["image"])], country_id)[qid]
            session.execute(text("UPDATE person SET gender = :g WHERE id = :p AND gender IS NULL"), {"g": c["gender"], "p": person_id})
            session.execute(text("UPDATE suggestion SET status = 'approved', wikidata_qid = :q, person_id = :p "
                                 "WHERE id = :i OR wikidata_qid = :q OR (lower(name) = lower(:n) AND status IN ('found', 'ambiguous', 'office_holder'))"),
                            {"q": qid, "p": person_id, "i": sid, "n": row.name})
            session.commit()
            added.append((person_id, qid, c["label"] or row.name, country_id))
            print(f"suggestions: added {c['label']} ({qid})")
    if added:
        now = datetime.now(timezone.utc)
        print(f"suggestions: {_bio_chunk(added, f'wikipedia-ai-{now:%Y-%m}', now)} of {len(added)} placed from Wikipedia")
    return len(added)


def run_suggestions_reject() -> int:
    with get_session() as session:
        targets = _suggestion_targets(session, sys.argv[2:])
        for sid, _ in targets:
            session.execute(text(
                "UPDATE suggestion SET status = 'rejected' WHERE id = :i OR (lower(name) = (SELECT lower(name) FROM suggestion WHERE id = :i) "
                "AND status IN ('pending', 'found', 'ambiguous', 'office_holder'))"), {"i": sid})
        session.commit()
    return len(targets)


_FORM_COLUMNS = {
    "report": ["id", "person_id", "page", "message", "contact", "status", "created_at", "ip_hash"],
    "suggestion": ["id", "name", "country", "link", "note", "contact", "status", "wikidata_qid", "person_id", "ip_hash", "created_at"],
}


def run_pull_forms() -> int:
    """Copies reports and suggestions sent on the live site (Supabase) into the
    local database, which the monthly review reads and the deploy then copies
    back, so a deploy never wipes them. Rows already here are left as they are
    (their status is decided here). A politician merged away locally since keeps
    the submission, without the link. No-op until SUPABASE_DATABASE_URL is set."""
    if not settings.supabase_database_url:
        print("pull forms: SUPABASE_DATABASE_URL not set, nothing to pull")
        return 0
    from sqlalchemy import create_engine
    live = create_engine(settings.supabase_database_url.replace("postgresql://", "postgresql+psycopg://", 1))
    pulled = 0
    with live.connect() as remote, get_session() as session:
        for table, cols in _FORM_COLUMNS.items():
            try:
                rows = [dict(r._mapping) for r in remote.execute(text(f"SELECT {', '.join(cols)} FROM {table}"))]
            except Exception as e:  # noqa: BLE001 -- first deploy: the live table doesn't exist yet
                print(f"pull forms: {table}: {str(e)[:120]}")
                remote.rollback()
                continue
            known = {r[0] for r in session.execute(text("SELECT id FROM person WHERE id = ANY(:p)"),
                                                   {"p": [r["person_id"] for r in rows if r["person_id"]]})}
            for r in rows:
                if r["person_id"] not in known:
                    r["person_id"] = None
            for start in range(0, len(rows), 1000):
                pulled += session.execute(text(
                    f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(':' + c for c in cols)}) ON CONFLICT (id) DO NOTHING"),
                    rows[start : start + 1000]).rowcount or 0
            session.commit()
    print(f"pull forms: {pulled} new submissions from the live site")
    return pulled


SITE = "https://polimap.wiki"
_WEB_PUBLIC = Path(__file__).resolve().parents[2] / "apps" / "web" / "public"


def run_indexnow() -> int:
    """Tells Bing (and Yandex, Seznam, Naver, which share IndexNow) about every page, so they don't
    wait to discover 750k profiles by crawling; Bing's index feeds ChatGPT search and Copilot. The key
    is the 32-hex-character file in apps/web/public, served at the site root as proof of ownership."""
    key_file = next(f for f in _WEB_PUBLIC.glob("*.txt") if len(f.stem) == 32 and f.read_text().strip() == f.stem)
    with get_session() as session:
        urls = [SITE, f"{SITE}/methodology", f"{SITE}/sources", f"{SITE}/changes", f"{SITE}/privacy", f"{SITE}/suggest"]
        urls += [f"{SITE}/countries/{iso}" for (iso,) in session.execute(text(
            "SELECT DISTINCT c.iso2 FROM country c JOIN person p ON p.country_id = c.id"))]
        urls += [f"{SITE}/politicians/{pid}" for (pid,) in session.execute(text("SELECT id FROM person ORDER BY id"))]
    sent = 0
    for start in range(0, len(urls), 10_000):  # the protocol's limit per request
        for attempt in range(5):  # refusals (429, a key check moments after deploy) pass with a pause
            r = httpx.post("https://api.indexnow.org/indexnow", timeout=120.0, json={
                "host": SITE.removeprefix("https://"), "key": key_file.stem, "keyLocation": f"{SITE}/{key_file.name}",
                "urlList": urls[start : start + 10_000]})
            if r.status_code in (200, 202):
                break
            time.sleep(30 * 2**attempt)
        time.sleep(2)
        if r.status_code not in (200, 202):
            print(f"indexnow: stopped at {start}: HTTP {r.status_code} {r.text[:200]}")
            break
        sent += len(urls[start : start + 10_000])
    print(f"indexnow: {sent} of {len(urls)} URLs submitted")
    return sent


def _close_reports(status: str) -> int:
    n = 0
    with get_session() as session:
        for prefix in sys.argv[2:]:
            n += session.execute(text("UPDATE report SET status = :s WHERE id::text LIKE :p AND status = 'open'"),
                                 {"s": status, "p": prefix + "%"}).rowcount
        session.commit()
    return n


def run_phase1() -> None:
    people = run_wikidata()
    print(f"wikidata: upserted {people} person/party records")

    for chamber in ("House", "Senate"):
        stats = run_voteview(chamber)
        print(f"voteview {chamber}: {stats['resolved']} votes written, "
              f"{stats['unresolved']} skipped (person not yet in DB)")
    print(f"scores: {run_scores()} DW-NOMINATE placements appended")


if __name__ == "__main__":
    result = {
        "world": run_world, "history": run_vote_history, "states": run_state_legislators,
        "bills": run_bills, "scores-history": run_scores_history, "brazil": run_brazil,
        "brazil-scores": run_brazil_scores, "merge": run_merge_duplicates, "affiliations": run_affiliations, "eu": run_eu_parliament, "eu-scores": run_eu_scores, "code-votes": run_code_votes, "executive": run_executive_actions, "link-parties": run_link_parties, "bios": run_bio_estimates, "bios-native": run_bio_native, "fr-municipales": run_fr_municipales, "br-tse": run_br_tse, "uk-members": run_uk_members, "fi-kuntavaalit": run_fi_kuntavaalit, "genders": run_genders, "fix-parties": run_fix_parties, "party-countries": run_party_countries, "insights": run_insights, "photos": run_photos, "nokken-poole": run_nokken_poole, "uk": run_uk_commons, "ca": run_ca_commons, "de": run_de_bundestag, "fr": run_fr_assemblee, "br-senate": run_br_senate, "es": run_es_congreso, "se": run_se_riksdag, "it": run_it_camera, "nl": run_nl_tweede_kamer, "cl": run_cl_camara, "ar": run_ar_diputados, "au": run_au_reps, "mx": run_mx_diputados, "pl": run_pl_sejm, "ie": run_ie_dail, "fi": run_fi_eduskunta, "dk": run_dk_folketing, "no": run_no_storting, "ch": run_ch_nationalrat, "cz": run_cz_psp, "pt": run_pt_assembleia, "at": run_at_nationalrat, "br-bills": run_br_bills, "authority": run_authority_scores,
        "match-seats": run_match_seats, "pull-forms": run_pull_forms, "indexnow": run_indexnow, "suggestions": run_suggestions, "suggestions-approve": run_suggestions_approve, "suggestions-reject": run_suggestions_reject,
        "report-fixed": lambda: _close_reports("fixed"), "report-rejected": lambda: _close_reports("rejected"),
    }.get(
        sys.argv[1] if sys.argv[1:] else "", run_phase1
    )()
    if result is not None:
        print(result)
