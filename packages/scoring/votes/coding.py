"""Codes roll-call texts (and law titles) by what a YES means for government
control: the vertical axis of the compass, which roll-call scaling can't
measure (it finds left/right). One Claude call per batch of texts; answers
are validated before they're stored.

Runs on the Claude API when ANTHROPIC_API_KEY is set, otherwise through the
Claude Code CLI (`claude -p`) on the signed-in subscription.
"""
import glob
import json
import os
import re
import shutil
import subprocess

import httpx

from packages.core.db import settings

MODEL = "claude-haiku-5-5"
MODEL_VERSION = f"{MODEL}-authority-v2"  # v2: personal freedom vs state power; economic regulation is left/right
BATCH = 100
_VALUES = {-1.0, -0.5, 0.0, 0.5, 1.0}

_INSTRUCTIONS = """You code legislative votes and executive actions for a political compass. Each numbered item is the text of a roll-call vote, the title of a law, or a presidential order or proclamation (English, Portuguese or other languages; old US records are in capitals).

The compass has two axes. Economics (taxes, spending, welfare, business or environmental regulation, trade, state ownership) is the LEFT/RIGHT axis: do NOT score it here. Score only the other axis, PERSONAL FREEDOM vs STATE POWER: what voting YES (or signing it) does to the state's power over individuals' liberty, speech, privacy, movement, religion, bodies and political opposition.
 1    = clearly more state power (new powers to police, surveil, censor, detain, deport or ban; emergency or war powers; curbs on courts, press, protest, elections or opponents; mandatory national service; criminalizing personal conduct; restricting rights)
 0.5  = somewhat more state power
 0    = touches rights or state power but is balanced or neutral
-0.5  = somewhat less state power
-1    = clearly less state power (repealing those powers, protecting civil liberties, privacy, speech, due process or gun rights, limiting surveillance or policing, decriminalizing, expanding personal freedoms)
null  = not about this axis: purely economic or budgetary measures, procedural votes (quorum, adjournment, rules for debate, motions to table or recommit), private relief bills, naming, commemorations, elections of officers, or too little information

Judge the measure itself, never which party proposed it. Answer with only a JSON array, one object per item, like [{"i": 1, "a": 0.5}, {"i": 2, "a": null}]."""


def build_prompt(texts: list[str]) -> str:
    return _INSTRUCTIONS + "\n\n" + "\n".join(f"{i}. {t[:400]}" for i, t in enumerate(texts, 1))


def parse_response(raw: str, n: int) -> dict[int, float | None]:
    """{item index (0-based): value} for well-formed answers only; anything
    malformed or out of range is dropped (that text is retried next run)."""
    match = re.search(r"\[.*\]", raw, re.S)
    if not match:
        return {}
    try:
        items = json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}
    out: dict[int, float | None] = {}
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("i"), int) or not 1 <= item["i"] <= n:
            continue
        a = item.get("a")
        if a is None:
            out[item["i"] - 1] = None
        elif isinstance(a, (int, float)) and float(a) in _VALUES:
            out[item["i"] - 1] = float(a)
    return out


class ClaudeLimit(Exception):
    """The subscription's usage limit (or a rate limit) was hit: stop and resume later.
    Not a RuntimeError, so per-item `except RuntimeError` skips don't swallow it."""


def _claude_cli() -> str:
    """claude on PATH, else the newest copy bundled with the VS Code extension."""
    found = os.environ.get("CLAUDE_BIN") or shutil.which("claude")
    if found:
        return found
    bundled = sorted(glob.glob(os.path.expanduser("~/.vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude*")))
    if not bundled:
        raise RuntimeError("no ANTHROPIC_API_KEY and no claude CLI found (set CLAUDE_BIN)")
    return bundled[-1]


def ask_claude(prompt: str, client: httpx.Client | None = None, max_tokens: int = 4000) -> str:
    """Haiku's text answer: the API when ANTHROPIC_API_KEY is set, else `claude -p`."""
    if not settings.anthropic_api_key:
        done = subprocess.run(
            [_claude_cli(), "-p", "--model", "haiku", "--output-format", "json", "--max-turns", "1", "--tools", ""],
            input=prompt, capture_output=True, text=True, encoding="utf-8", timeout=300,
        )
        if done.returncode != 0:
            try:  # the reason is in the JSON's "result", past the session fields
                reason = str(json.loads(done.stdout).get("result") or "")
            except (json.JSONDecodeError, AttributeError):
                reason = done.stderr or done.stdout
            if "limit" in reason.lower() or "rate" in reason.lower():
                raise ClaudeLimit(reason[:200])
            raise RuntimeError(f"claude -p failed: {reason[:300]}")
        return json.loads(done.stdout).get("result", "")
    response = (client or httpx).post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": settings.anthropic_api_key, "anthropic-version": "2023-06-01"},
        json={"model": MODEL, "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]},
        timeout=120.0,
    )
    response.raise_for_status()
    return "".join(b.get("text", "") for b in response.json()["content"])


def code_batch(texts: list[str], client: httpx.Client) -> dict[int, float | None]:
    return parse_response(ask_claude(build_prompt(texts), client), len(texts))
