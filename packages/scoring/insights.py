"""The home page charts, computed from the database and stored as JSON in
the insight table (rerun with the monthly rescoring). Each returns a list of
points {label, x, y, ...} on the standard compass (x: -1 left .. +1 right,
y: -1 libertarian .. +1 authoritarian)."""
from sqlalchemy import text
from sqlalchemy.orm import Session

VOTE_AXES = "('00000000-0000-0000-0000-000000000101','00000000-0000-0000-0000-000000000103')"
LR_AXES = "('00000000-0000-0000-0000-000000000101','00000000-0000-0000-0000-000000000103','00000000-0000-0000-0000-000000000105')"
AUTH_AXIS = "'00000000-0000-0000-0000-000000000106'"

# everyone's current placement: their own votes first for x, the vote-blended score first for y
_PLACED = f"""
    lx AS (SELECT DISTINCT ON (person_id) person_id, value FROM score WHERE axis_id IN {LR_AXES}
           ORDER BY person_id, (method = 'votes') DESC, computed_at DESC),
    ly AS (SELECT DISTINCT ON (person_id) person_id, value FROM score WHERE axis_id = {AUTH_AXIS}
           ORDER BY person_id, (method = 'combined') DESC, computed_at DESC)"""

_CHAMBERS = {  # national chambers with roll calls, and the country whose government sits in them
    "00000000-0000-0000-0000-000000000002": "US", "00000000-0000-0000-0000-000000000005": "BR",
    "00000000-0000-0000-0000-000000000007": "GB", "00000000-0000-0000-0000-000000000008": "CA",
    "00000000-0000-0000-0000-000000000009": "DE", "00000000-0000-0000-0000-000000000012": "FR",
    "00000000-0000-0000-0000-000000000014": "ES", "00000000-0000-0000-0000-000000000015": "SE",
    "00000000-0000-0000-0000-000000000016": "NL", "00000000-0000-0000-0000-000000000017": "IT",
    "00000000-0000-0000-0000-000000000018": "CL", "00000000-0000-0000-0000-000000000019": "AR",
    "00000000-0000-0000-0000-000000000020": "AU", "00000000-0000-0000-0000-000000000021": "MX",
    "00000000-0000-0000-0000-000000000022": "PL", "00000000-0000-0000-0000-000000000023": "CZ",
    "00000000-0000-0000-0000-000000000024": "NO", "00000000-0000-0000-0000-000000000025": "DK",
    "00000000-0000-0000-0000-000000000026": "FI", "00000000-0000-0000-0000-000000000027": "IE",
    "00000000-0000-0000-0000-000000000028": "CH", "00000000-0000-0000-0000-000000000029": "AT",
    "00000000-0000-0000-0000-000000000030": "PT", "00000000-0000-0000-0000-000000000031": "UA",
}


_SHORT = {"French National Assembly": "France", "UK House of Commons": "UK", "Canada House of Commons": "Canada",
          "Brazil Chamber of Deputies": "Brazil", "Brazil Federal Senate": "Brazil Senate", "German Bundestag": "Germany",
          "European Parliament": "EU", "Spain Congress of Deputies": "Spain", "Sweden Riksdag": "Sweden",
          "Netherlands House of Representatives": "Netherlands", "Italy Chamber of Deputies": "Italy",
          "Chile Chamber of Deputies": "Chile", "Argentina Chamber of Deputies": "Argentina",
          "Australia House of Representatives": "Australia", "Mexico Chamber of Deputies": "Mexico",
          "Poland Sejm": "Poland", "Czech Chamber of Deputies": "Czechia", "Norway Storting": "Norway",
          "Denmark Folketing": "Denmark", "Finland Eduskunta": "Finland", "Ireland Dáil": "Ireland",
          "Swiss National Council": "Switzerland", "Austria National Council": "Austria",
          "Portugal Assembly of the Republic": "Portugal", "Ukraine Verkhovna Rada": "Ukraine"}


def _f(v) -> float | None:
    return round(float(v), 3) if v is not None else None


def countries(session: Session, limit: int = 12) -> list[dict]:
    """The average politician of each of the largest countries."""
    rows = session.execute(text(f"""WITH {_PLACED}
        SELECT c.iso2, c.name, count(*) n, avg(lx.value) x, avg(ly.value) y
        FROM person p JOIN country c ON c.id = p.country_id JOIN lx ON lx.person_id = p.id JOIN ly ON ly.person_id = p.id
        WHERE c.iso2 <> 'EU' GROUP BY c.iso2, c.name HAVING count(*) >= 2000 ORDER BY n DESC LIMIT :limit"""),
        {"limit": limit}).all()
    return [{"label": r.iso2, "name": r.name, "n": r.n, "x": _f(r.x), "y": _f(r.y)} for r in rows]


def laws(session: Session, years: int = 4) -> list[dict]:
    """Where the measures each parliament passed in the last `years` lean: x is
    the average position of the members who voted yes, y the average of the
    texts' personal-freedom coding (procedural and economic items excluded)."""
    rows = session.execute(text(f"""
        WITH ideal AS (SELECT person_id, avg(value) x FROM score WHERE axis_id IN {VOTE_AXES} GROUP BY person_id),
        passed AS MATERIALIZED (
            SELECT e.id, e.body_id, md5(coalesce(e.description, e.question)) h FROM vote_event e
            WHERE e.date >= current_date - (365 * :years)
              AND (e.result ILIKE ANY (ARRAY['%pass%', '%adopt%', '%approv%', '%agreed%']) )),
        yes AS (SELECT p.id, p.body_id, avg(i.x) x FROM passed p
                JOIN vote_cast vc ON vc.vote_event_id = p.id AND vc.option = 'yes' JOIN ideal i ON i.person_id = vc.person_id
                GROUP BY p.id, p.body_id)
        SELECT b.name, count(*) n, avg(y.x) x, avg(tc.authority) FILTER (WHERE tc.authority IS NOT NULL) a
        FROM yes y JOIN passed p ON p.id = y.id JOIN body b ON b.id = y.body_id
        LEFT JOIN text_coding tc ON tc.text_md5 = p.h
        GROUP BY b.name HAVING count(*) >= 50 ORDER BY n DESC"""), {"years": years}).all()
    return [{"label": _SHORT.get(r.name, r.name), "name": r.name, "n": r.n, "x": _f(r.x), "y": _f(r.a)}
            for r in rows if r.x is not None and r.a is not None]


# the head of government's group in the chamber, for leaders who don't sit in it and whose party
# isn't on the members' records (French deputies are listed by group only; Wikidata has Chile's
# president as an independent). shortcut: hand-kept, update when the government changes
_GOV_GROUP = {"FR": "EPR", "CL": "PREP"}


def government(session: Session, leaders: dict[str, str]) -> list[dict]:
    """Per chamber, today's members of the head of government's party vs. all
    other current members. leaders: {iso2: Wikidata QID of the head of government}."""
    out = []
    for body_id, iso in _CHAMBERS.items():
        qid = leaders.get(iso)
        if not qid:
            continue
        # the government side is the leader's group in that chamber when they sit in it
        # ("CDU/CSU", "EPR", "Liberal"), else their party (a US president isn't in the House)
        r = session.execute(text(f"""WITH {_PLACED},
            leader AS (SELECT id, party_id FROM person WHERE wikidata_qid = :q),
            leader_group AS (SELECT party_id FROM (
                (SELECT t.party_id, 0 AS pick FROM term t WHERE t.person_id = (SELECT id FROM leader) AND t.body_id = :b
                 AND t.party_id IS NOT NULL ORDER BY t.end_date IS NULL DESC, t.start_date DESC NULLS LAST LIMIT 1)
                UNION ALL
                (SELECT t.party_id, 1 FROM term t JOIN party pa ON pa.id = t.party_id
                 WHERE t.body_id = :b AND t.end_date IS NULL AND pa.name = :g LIMIT 1)) x ORDER BY pick LIMIT 1),
            seated AS (SELECT DISTINCT ON (person_id) person_id, party_id AS group_id FROM term
                       WHERE body_id = :b AND end_date IS NULL ORDER BY person_id, start_date DESC NULLS LAST),
            side AS (SELECT s.person_id,
                       CASE WHEN (SELECT party_id FROM leader_group) IS NOT NULL THEN s.group_id = (SELECT party_id FROM leader_group)
                            ELSE p.party_id = (SELECT party_id FROM leader) END AS is_gov
                     FROM seated s JOIN person p ON p.id = s.person_id)
            SELECT (SELECT coalesce(pa.short_name, pa.name) FROM party pa
                    WHERE pa.id = coalesce((SELECT party_id FROM leader_group), (SELECT party_id FROM leader))) party,
              avg(lx.value) FILTER (WHERE side.is_gov) gx, avg(ly.value) FILTER (WHERE side.is_gov) gy,
              avg(lx.value) FILTER (WHERE side.is_gov IS NOT TRUE) ox, avg(ly.value) FILTER (WHERE side.is_gov IS NOT TRUE) oy
            FROM side JOIN lx ON lx.person_id = side.person_id JOIN ly ON ly.person_id = side.person_id"""),
            {"q": qid, "b": body_id, "g": _GOV_GROUP.get(iso)}).one()
        if r.gx is not None and r.ox is not None:
            out.append({"label": iso, "party": r.party, "gov": {"x": _f(r.gx), "y": _f(r.gy)}, "opp": {"x": _f(r.ox), "y": _f(r.oy)}})
    return out


def gender(session: Session, limit: int = 10) -> list[dict]:
    """Per large country, the average woman and the average man in politics."""
    rows = session.execute(text(f"""WITH {_PLACED}
        SELECT c.iso2, count(*) FILTER (WHERE p.gender = 'female') nf,
          avg(lx.value) FILTER (WHERE p.gender = 'female') fx, avg(ly.value) FILTER (WHERE p.gender = 'female') fy,
          avg(lx.value) FILTER (WHERE p.gender = 'male') mx, avg(ly.value) FILTER (WHERE p.gender = 'male') my
        FROM person p JOIN country c ON c.id = p.country_id JOIN lx ON lx.person_id = p.id JOIN ly ON ly.person_id = p.id
        WHERE p.gender IN ('female', 'male') AND c.iso2 <> 'EU'
        GROUP BY c.iso2 HAVING count(*) FILTER (WHERE p.gender = 'female') >= 300 ORDER BY count(*) DESC LIMIT :limit"""),
        {"limit": limit}).all()
    return [{"label": r.iso2, "women": {"x": _f(r.fx), "y": _f(r.fy)}, "men": {"x": _f(r.mx), "y": _f(r.my)}, "n_women": r.nf}
            for r in rows]


def says_votes(session: Session, limit: int = 8) -> list[dict]:
    """People whose own roll-call record sits furthest from their party label:
    a = where the party puts them, b = where their votes put them (x from votes,
    y from their vote-blended score). Needs 1,000+ votes, a party with a position;
    "independent politician" isn't a party, so it's excluded upstream."""
    rows = session.execute(text(f"""
        WITH v AS (SELECT DISTINCT ON (person_id) person_id, value, n_evidence FROM score
                   WHERE method = 'votes' AND axis_id IN {VOTE_AXES} ORDER BY person_id, computed_at DESC),
             ly AS (SELECT DISTINCT ON (person_id) person_id, value FROM score WHERE axis_id = {AUTH_AXIS}
                    ORDER BY person_id, (method = 'combined') DESC, computed_at DESC)
        SELECT p.full_name, coalesce(pa.short_name, pa.name) party, pa.position px, pa.authority py, v.value vx, ly.value vy
        FROM v JOIN person p ON p.id = v.person_id JOIN party pa ON pa.id = p.party_id JOIN ly ON ly.person_id = p.id
        WHERE v.n_evidence >= 1000 AND pa.position IS NOT NULL AND pa.authority IS NOT NULL
        ORDER BY abs(v.value - pa.position) DESC LIMIT :limit"""), {"limit": limit}).all()
    return [{"label": r.full_name, "party": r.party, "says": {"x": _f(r.px), "y": _f(r.py)}, "votes": {"x": _f(r.vx), "y": _f(r.vy)}}
            for r in rows]


# ---- year by year (the home page time sliders) -------------------------------------------------
FIRST_YEAR = 1900

# who sat in a parliament in year y: a term overlapping it. An open-ended term older than 12 years
# is a missing end date on Wikidata, so it counts for 4 years instead of forever.
_TERM_END = """coalesce(t.end_date, CASE WHEN t.start_date > current_date - 4380 THEN current_date
                                        ELSE t.start_date + 1461 END)"""
_SEATED = f"""yrs AS (SELECT generate_series(:first, extract(year FROM current_date)::int) AS y),
    seated AS MATERIALIZED (
        SELECT DISTINCT yrs.y, t.person_id, t.body_id, t.party_id FROM yrs
        JOIN term t ON t.start_date <= make_date(yrs.y, 12, 31) AND {_TERM_END} >= make_date(yrs.y, 1, 1)
        JOIN body b ON b.id = t.body_id AND b.level <> 'state')"""

# Brazil's presidents and their parties as the Chamber writes them (its largest party is often not
# the president's); shortcut: a hand-kept table, update it when the presidency changes
_BR_PRESIDENT_PARTY = [(2003, 2010, "PT"), (2011, 2015, "PT"), (2016, 2018, "MDB"), (2019, 2019, "PSL"),
                       (2020, 2021, None), (2022, 2022, "PL"), (2023, 2100, "PT")]


def _by_year(rows, make) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for r in rows:
        out.setdefault(str(r.y), []).append(make(r))
    return out


def countries_by_year(session: Session) -> dict[str, list[dict]]:
    """Each year: the average member of each country's parliaments seated that year."""
    rows = session.execute(text(f"""WITH {_PLACED}, {_SEATED},
        people AS (SELECT DISTINCT y, person_id FROM seated)
        SELECT y, c.iso2, avg(lx.value) x, avg(ly.value) yv FROM people s JOIN person p ON p.id = s.person_id
        JOIN country c ON c.id = p.country_id JOIN lx ON lx.person_id = p.id JOIN ly ON ly.person_id = p.id
        WHERE c.iso2 <> 'EU' GROUP BY y, c.iso2 HAVING count(*) >= 20 ORDER BY y"""), {"first": FIRST_YEAR}).all()
    return _by_year(rows, lambda r: {"label": r.iso2, "x": _f(r.x), "y": _f(r.yv)})


def laws_by_year(session: Session) -> dict[str, list[dict]]:
    """Each year: where the measures each parliament passed that year lean."""
    rows = session.execute(text(f"""
        WITH ideal AS (SELECT person_id, avg(value) x FROM score WHERE axis_id IN {VOTE_AXES} GROUP BY person_id),
        passed AS MATERIALIZED (
            SELECT e.id, e.body_id, extract(year FROM e.date)::int AS y, md5(coalesce(e.description, e.question)) h
            FROM vote_event e WHERE e.date >= make_date(:first, 1, 1)
              AND e.result ILIKE ANY (ARRAY['%pass%', '%adopt%', '%approv%', '%agreed%'])),
        yes AS (SELECT p.id, avg(i.x) x FROM passed p JOIN vote_cast vc ON vc.vote_event_id = p.id AND vc.option = 'yes'
                JOIN ideal i ON i.person_id = vc.person_id GROUP BY p.id)
        SELECT p.y, b.name, avg(yes.x) x, avg(tc.authority) FILTER (WHERE tc.authority IS NOT NULL) a,
               count(tc.authority) coded
        FROM passed p JOIN yes ON yes.id = p.id JOIN body b ON b.id = p.body_id
        LEFT JOIN text_coding tc ON tc.text_md5 = p.h
        GROUP BY p.y, b.name HAVING count(tc.authority) >= 5 ORDER BY p.y"""), {"first": FIRST_YEAR}).all()
    return _by_year(rows, lambda r: {"label": _SHORT.get(r.name, r.name), "name": r.name, "x": _f(r.x), "y": _f(r.a)})


def gender_by_year(session: Session) -> dict[str, list[dict]]:
    """Each year: the average woman and man seated in each country's parliaments."""
    rows = session.execute(text(f"""WITH {_PLACED}, {_SEATED},
        people AS (SELECT DISTINCT y, person_id FROM seated)
        SELECT y, c.iso2,
          avg(lx.value) FILTER (WHERE p.gender = 'female') fx, avg(ly.value) FILTER (WHERE p.gender = 'female') fy,
          avg(lx.value) FILTER (WHERE p.gender = 'male') mx, avg(ly.value) FILTER (WHERE p.gender = 'male') my
        FROM people s JOIN person p ON p.id = s.person_id JOIN country c ON c.id = p.country_id
        JOIN lx ON lx.person_id = p.id JOIN ly ON ly.person_id = p.id
        WHERE p.gender IN ('female', 'male') AND c.iso2 <> 'EU'
        GROUP BY y, c.iso2 HAVING count(*) FILTER (WHERE p.gender = 'female') >= 10 ORDER BY y"""),
        {"first": FIRST_YEAR}).all()
    return _by_year(rows, lambda r: {"label": r.iso2, "women": {"x": _f(r.fx), "y": _f(r.fy)}, "men": {"x": _f(r.mx), "y": _f(r.my)}})


def government_by_year(session: Session, us_president_party: dict[int, str]) -> dict[str, list[dict]]:
    """Each year, per chamber: members of the governing party vs. everyone else seated.
    Governing party: US the president's (Voteview), Brazil the president's (table above),
    the parliamentary systems (UK, Canada, Germany, France) the largest group seated that year."""
    party_names = dict(session.execute(text("SELECT id, name FROM party")).all())
    seats = session.execute(text(f"""WITH {_PLACED}, {_SEATED}
        SELECT s.y, s.body_id::text body, s.party_id, lx.value x, ly.value yv FROM seated s
        JOIN lx ON lx.person_id = s.person_id JOIN ly ON ly.person_id = s.person_id
        WHERE s.body_id::text = ANY(:bodies)"""), {"first": FIRST_YEAR, "bodies": list(_CHAMBERS)}).all()
    groups: dict[tuple, list] = {}
    for r in seats:
        groups.setdefault((r.y, r.body), []).append(r)
    out: dict[str, list[dict]] = {}
    for (year, body), members in sorted(groups.items()):
        iso = _CHAMBERS[body]
        names = [party_names.get(m.party_id) for m in members]
        if iso == "US":
            gov = us_president_party.get(year)
        elif iso == "BR":
            gov = next((p for a, b, p in _BR_PRESIDENT_PARTY if a <= year <= b), None)
        else:
            counts: dict[str, int] = {}
            for n in names:
                if n:
                    counts[n] = counts.get(n, 0) + 1
            gov = max(counts, key=counts.get) if counts else None
        if not gov:
            continue
        g = [m for m, n in zip(members, names) if n == gov]
        o = [m for m, n in zip(members, names) if n != gov]
        if len(g) < 5 or len(o) < 5:
            continue
        mean = lambda xs, k: _f(sum(getattr(m, k) for m in xs) / len(xs))  # noqa: E731
        out.setdefault(str(year), []).append({"label": iso, "party": gov, "gov": {"x": mean(g, "x"), "y": mean(g, "yv")},
                                              "opp": {"x": mean(o, "x"), "y": mean(o, "yv")}})
    return out


# ---- this month (the /changes page) ------------------------------------------------------------

def changes(session: Session, days: int = 31, movers: int = 12) -> dict:
    """What changed in the last `days`: who moved most on the left-right axis by
    their own votes (latest placement against one from 3+ weeks earlier, in the
    same chamber series, 50+ votes), what each parliament passed (with the
    personal-freedom lean of a few of those texts), and how many people got their
    first placement."""
    moved = session.execute(text(f"""
        WITH s AS (SELECT person_id, model_version, value, computed_at, n_evidence FROM score
                   WHERE method = 'votes' AND axis_id IN {VOTE_AXES} AND computed_at > now() - interval '120 days'),
        latest AS (SELECT DISTINCT ON (person_id, model_version) * FROM s ORDER BY person_id, model_version, computed_at DESC),
        prev AS (SELECT DISTINCT ON (s.person_id, s.model_version) s.person_id, s.model_version, s.value FROM s
                 JOIN latest l ON l.person_id = s.person_id AND l.model_version = s.model_version
                 WHERE s.computed_at < l.computed_at - interval '20 days'
                 ORDER BY s.person_id, s.model_version, s.computed_at DESC)
        SELECT p.id, p.full_name, c.name country, coalesce(pa.short_name, pa.name) party, prev.value a, latest.value b
        FROM latest JOIN prev ON prev.person_id = latest.person_id AND prev.model_version = latest.model_version
        JOIN person p ON p.id = latest.person_id LEFT JOIN country c ON c.id = p.country_id LEFT JOIN party pa ON pa.id = p.party_id
        WHERE latest.computed_at > now() - (interval '1 day' * :days) AND coalesce(latest.n_evidence, 0) >= 50
        ORDER BY abs(latest.value - prev.value) DESC LIMIT :n"""), {"days": days, "n": movers}).all()
    passed = session.execute(text("""
        WITH passed AS (SELECT b.name, coalesce(e.description, e.question) t, tc.authority a, e.date d
                        FROM vote_event e JOIN body b ON b.id = e.body_id
                        LEFT JOIN text_coding tc ON tc.text_md5 = md5(coalesce(e.description, e.question))
                        WHERE e.date > current_date - :days
                          AND e.result ILIKE ANY (ARRAY['%pass%', '%adopt%', '%approv%', '%agreed%', '%carried%'])),
        counts AS (SELECT name, count(*) n FROM passed GROUP BY name HAVING count(*) >= 3),
        -- one line per text (a bill is often voted several times), clearest lean first
        ranked AS (SELECT name, t, max(a) a, row_number() OVER (PARTITION BY name ORDER BY abs(max(a)) DESC NULLS LAST, max(d) DESC) rn
                   FROM passed WHERE t IS NOT NULL GROUP BY name, t)
        SELECT c.name, c.n, array_agg(r.t ORDER BY r.rn) titles, array_agg(r.a ORDER BY r.rn) leans
        FROM counts c JOIN ranked r ON r.name = c.name AND r.rn <= 3 GROUP BY c.name, c.n ORDER BY c.n DESC"""), {"days": days}).all()
    newly = session.execute(text("""SELECT count(*) FROM (SELECT person_id FROM score GROUP BY person_id
                                    HAVING min(computed_at) > now() - (interval '1 day' * :days)) x"""), {"days": days}).scalar_one()
    return {
        "days": days,
        "movers": [{"id": str(r.id), "name": r.full_name, "country": r.country, "party": r.party, "from": _f(r.a), "to": _f(r.b)}
                   for r in moved],
        "parliaments": [{"label": _SHORT.get(r.name, r.name), "passed": r.n,
                         "examples": [{"title": t, "lean": _f(a)} for t, a in zip(r.titles or [], r.leans or []) if t]}
                        for r in passed],
        "newly_placed": newly,
    }
