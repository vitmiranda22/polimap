import random

from packages.scoring.votes.ideal_points import estimate


def test_two_blocs_separate_with_anchor_positive() -> None:
    """Two parties that vote against each other land on opposite ends of dim1,
    the anchored party on the positive side, and a centrist in between."""
    rng = random.Random(0)
    votes: dict = {}
    for r in range(60):
        for m in range(20):  # left bloc: yes on even roll calls
            votes.setdefault(f"L{m}", {})[r] = 1 if (r % 2 == 0) ^ (rng.random() < 0.05) else -1
        for m in range(20):  # right bloc: the opposite
            votes.setdefault(f"R{m}", {})[r] = -1 if (r % 2 == 0) ^ (rng.random() < 0.05) else 1
        votes.setdefault("C", {})[r] = 1 if rng.random() < 0.5 else -1  # centrist: coin flips

    est = estimate(votes, anchor={f"R{m}" for m in range(20)})
    left = [est[f"L{m}"][0] for m in range(20)]
    right = [est[f"R{m}"][0] for m in range(20)]
    assert max(left) < -0.5 and min(right) > 0.5
    assert min(left) < est["C"][0] < max(right) and abs(est["C"][0]) < 0.5
    assert est["L0"][2] == 60  # vote count reported


def test_too_few_votes_is_skipped() -> None:
    assert estimate({"a": {1: 1}, "b": {1: -1}}) == {}
