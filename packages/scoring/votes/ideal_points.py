"""Roll-call scaling for legislatures without published scores (DW-NOMINATE
only covers the US). Places members in two dimensions from yes/no votes alone
via an SVD of the centred vote matrix: the quick standard approximation of
ideal-point models (ARCHITECTURE.md §8.2). Validated against DW-NOMINATE on
US data before use (scripts/validate_ideal_points.py).
shortcut: SVD, not a Bayesian IRT model; upgrade if per-member uncertainty is needed.
"""
from collections.abc import Hashable

import numpy as np

MIN_MINORITY = 0.025  # drop near-unanimous roll calls: they separate no one
MIN_VOTES = 20  # members with fewer yes/no votes are too uncertain to place


def estimate(
    votes: dict[Hashable, dict[Hashable, int]], anchor: set[Hashable] | None = None
) -> dict[Hashable, tuple[float, float, int]]:
    """votes: {member: {roll_call: +1 yes / -1 no}}. Returns {member: (dim1,
    dim2, n_votes)}, each dimension scaled to [-1, 1]. `anchor` members (e.g. a
    right-wing party) are made positive on dim1 so direction is stable.
    """
    members = [m for m, v in votes.items() if len(v) >= MIN_VOTES]
    rolls = sorted({r for m in members for r in votes[m]}, key=str)
    if len(members) < 3 or len(rolls) < 3:
        return {}
    row = {m: i for i, m in enumerate(members)}
    col = {r: j for j, r in enumerate(rolls)}
    x = np.zeros((len(members), len(rolls)))
    seen = np.zeros_like(x, dtype=bool)
    for m in members:
        for r, v in votes[m].items():
            x[row[m], col[r]] = v
            seen[row[m], col[r]] = True

    yes = ((x > 0) & seen).sum(axis=0)
    total = seen.sum(axis=0)
    minority = np.minimum(yes, total - yes) / np.maximum(total, 1)
    keep = minority >= MIN_MINORITY
    x, seen = x[:, keep], seen[:, keep]
    if x.shape[1] < 3:
        return {}

    # centre each roll call on its observed mean; missing votes stay at 0 (neutral)
    means = np.where(seen, x, 0).sum(axis=0) / np.maximum(seen.sum(axis=0), 1)
    centred = np.where(seen, x - means, 0.0)
    u, s, _ = np.linalg.svd(centred, full_matrices=False)
    dims = u[:, :2] * s[:2]
    # long attendance records shouldn't dominate: divide by each member's vote count
    dims = dims / np.sqrt(np.maximum(seen.sum(axis=1), 1))[:, None]
    dims = dims / np.maximum(np.abs(dims).max(axis=0), 1e-12)

    if anchor:
        idx = [row[m] for m in anchor if m in row]
        if idx and dims[idx, 0].mean() < 0:
            dims[:, 0] *= -1
    counts = seen.sum(axis=1)
    return {m: (float(dims[i, 0]), float(dims[i, 1]), int(counts[i])) for m, i in row.items()}


def orient(
    placed: dict[Hashable, tuple[float, float, int]], left: "set | list[set]", right: "set | list[set]"
) -> dict[Hashable, tuple[float, float, int]]:
    """Rotates estimate()'s two dimensions so dim1 runs from the left side's
    centre to the right side's (left negative), for chambers whose main split
    isn't left/right (European Parliament: pro/anti-EU; a big majority:
    government vs opposition). Each side is a set of members, or a list of
    sets (one per party) weighted equally, so a large governing party doesn't
    swamp small ones. Each dimension is rescaled to [-1, 1]."""
    pts = np.array([(d1, d2) for d1, d2, _ in placed.values()])
    keys = list(placed)

    def centre(side) -> np.ndarray:
        groups = [side] if isinstance(side, set) else side
        centres = [pts[idx].mean(axis=0) for g in groups if (idx := [i for i, k in enumerate(keys) if k in g])]
        return np.mean(centres, axis=0)

    v = centre(right) - centre(left)
    v = v / np.linalg.norm(v)
    rotated = np.column_stack([pts @ v, pts @ np.array([-v[1], v[0]])])
    rotated = rotated / np.maximum(np.abs(rotated).max(axis=0), 1e-12)
    return {k: (float(rotated[i, 0]), float(rotated[i, 1]), placed[k][2]) for i, k in enumerate(keys)}
