"""Checks our roll-call scaling against Voteview's DW-NOMINATE on US data
(ARCHITECTURE.md §8.2: correlation must exceed 0.9 before the method is used
for legislatures without published scores). Run: python -m scripts.validate_ideal_points
"""
import sys

import numpy as np
from sqlalchemy import text

from packages.core.db import get_session
from packages.scoring.votes.ideal_points import estimate


def validate(prefix: str) -> float:
    with get_session() as s:
        rows = s.execute(text(
            "SELECT vc.person_id, vc.vote_event_id, vc.option FROM vote_cast vc JOIN vote_event e ON e.id = vc.vote_event_id "
            "WHERE e.source_ids->>'voteview' LIKE :p AND vc.option IN ('yes', 'no')"
        ), {"p": f"{prefix}-%"}).all()
        nominate = dict(s.execute(text(
            "SELECT DISTINCT ON (s.person_id) s.person_id, s.value FROM score s JOIN axis a ON a.id = s.axis_id "
            "WHERE a.key = 'nominate_dim1' ORDER BY s.person_id, s.computed_at DESC"
        )).all())
        republicans = set(s.execute(text(
            "SELECT t.person_id FROM term t JOIN party p ON p.id = t.party_id WHERE p.name LIKE 'Republican%'"
        )).scalars())
    votes: dict = {}
    for person, event, option in rows:
        votes.setdefault(person, {})[event] = 1 if option == "yes" else -1
    est = estimate(votes, anchor=republicans)
    common = [p for p in est if p in nominate]
    r = float(np.corrcoef([est[p][0] for p in common], [float(nominate[p]) for p in common])[0, 1])
    print(f"{prefix}: {len(common)} members, correlation with DW-NOMINATE dim1 = {r:.3f}")
    return r


if __name__ == "__main__":
    results = [validate(p) for p in (sys.argv[1:] or ["H119", "S119", "H111", "S111"])]
    sys.exit(0 if min(results) > 0.9 else 1)
