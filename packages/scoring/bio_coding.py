"""Places politicians that no structured source covers, from the opening of
their Wikipedia article: Claude reads it and estimates both compass axes,
or says it can't tell. Shown on the page as an AI estimate from the biography.
"""
import json
import re

import httpx

from packages.scoring.votes.coding import MODEL, ask_claude

MODEL_VERSION = f"{MODEL}-bio-v1"
BATCH = 40
_STEPS = {-1.0, -0.75, -0.5, -0.25, 0.0, 0.25, 0.5, 0.75, 1.0}

_INSTRUCTIONS = """You place politicians on a political compass from the opening of their Wikipedia article. Use international meanings of words, never a country's local usage (e.g. "liberal" in Brazil means right-wing; here judge the actual positions).

x = economics, -1 (left: redistribution, state ownership, strong labour/welfare) to +1 (right: free market, low taxes, privatisation).
y = personal freedom vs state power, -1 (libertarian: civil liberties, minimal policing and censorship) to +1 (authoritarian: strong state, censorship, repression, nationalism enforced by the state, military rule).
Allowed values: -1, -0.75, -0.5, -0.25, 0, 0.25, 0.5, 0.75, 1, or null.

Base it on what the text says: their party, movement, stated ideology, or what they did (e.g. a minister of a military dictatorship, a communist party member, a Christian democrat). If the text gives no political signal for an axis, use null for it; do not guess from nationality, era or job alone. Also give the party or movement named in the text, else null.

Answer with only a JSON array, one object per person, like [{"i": 1, "x": -0.5, "y": 0.25, "party": "Labour Party"}, {"i": 2, "x": null, "y": null, "party": null}]."""


def build_prompt(bios: list[tuple[str, str]]) -> str:
    """bios: [(name, intro)]"""
    return _INSTRUCTIONS + "\n\n" + "\n\n".join(f"{i}. {name}: {intro[:900]}" for i, (name, intro) in enumerate(bios, 1))


def parse_response(raw: str, n: int) -> dict[int, dict]:
    """{0-based index: {x, y, party}}; malformed items and values off the grid are dropped."""
    match = re.search(r"\[.*\]", raw, re.S)
    try:
        items = json.loads(match.group(0)) if match else []
    except json.JSONDecodeError:
        return {}
    out: dict[int, dict] = {}
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("i"), int) or not 1 <= item["i"] <= n:
            continue
        clean = {}
        for axis in ("x", "y"):
            v = item.get(axis)
            clean[axis] = float(v) if isinstance(v, (int, float)) and float(v) in _STEPS else None
        party = item.get("party")
        clean["party"] = party[:120] if isinstance(party, str) and party.strip() else None
        out[item["i"] - 1] = clean
    return out


def place_batch(bios: list[tuple[str, str]], client: httpx.Client | None = None) -> dict[int, dict]:
    return parse_response(ask_claude(build_prompt(bios), client), len(bios))
