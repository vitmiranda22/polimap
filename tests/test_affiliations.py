from datetime import date

from packages.ingest.connectors.eu_parliament import term_of
from packages.ingest.connectors.wikidata_affiliations import parse_affiliations, pick_current, position


def test_pick_current_prefers_ongoing_then_latest() -> None:
    d = date
    assert pick_current([("old", d(1980, 1, 1), None), ("new", d(2000, 1, 1), None)]) == "new"
    assert pick_current([("open", None, None), ("ended", d(2000, 1, 1), d(2010, 1, 1))]) == "open"
    assert pick_current([("a", None, d(1990, 1, 1)), ("b", None, d(2005, 1, 1))]) == "b"
    assert pick_current([]) is None


def test_position_alignment_beats_ideologies() -> None:
    lr, auth, basis = position({"Q178598"}, "Q737014")  # libertarianism, but stated centre-left
    assert (lr, auth, basis) == (-0.3, -0.9, "alignment")
    lr, auth, basis = position({"Q121254", "Q189280"})  # social democracy + democratic socialism
    assert basis == "ideologies" and lr < 0
    assert position({"Q-unknown"}) == (None, None, None)


def test_parse_affiliations() -> None:
    rows = [
        ["<http://www.wikidata.org/entity/Q1>", '"party"', "<http://www.wikidata.org/entity/Q10>", '"1980-02-10T00:00:00Z"^^xsd', "", ""],
        ["<http://www.wikidata.org/entity/Q1>", '"office"', "<http://www.wikidata.org/entity/Q20>", '"2023-01-01T00:00:00Z"^^xsd', "", '"president of Brazil"@en'],
        ["<http://www.wikidata.org/entity/Q1>", '"ideology"', "<http://www.wikidata.org/entity/Q121254>", "", "", ""],
    ]
    assert parse_affiliations(rows) == {"Q1": {"party": "Q10", "office": "President of Brazil", "ideologies": {"Q121254"}}}


def test_ep_term_of() -> None:
    assert term_of(date(2020, 5, 1)) == 9 and term_of(date(2025, 1, 1)) == 10


def test_orient_puts_left_group_negative() -> None:
    from packages.scoring.votes.ideal_points import orient

    # main split is vertical (dim2), left/right is mostly along dim1 here reversed
    placed = {"l1": (0.5, -0.1, 9), "l2": (0.4, 0.1, 9), "r1": (-0.5, 0.0, 9), "r2": (-0.6, 0.1, 9), "c": (0.0, 0.9, 9)}
    out = orient(placed, {"l1", "l2"}, {"r1", "r2"})
    assert out["l1"][0] < out["c"][0] < out["r1"][0]
    assert max(abs(v[0]) for v in out.values()) == 1.0


def test_coding_parse_response_validates() -> None:
    from packages.scoring.votes.coding import build_prompt, parse_response

    raw = 'Sure:\n[{"i": 1, "a": 1}, {"i": 2, "a": null}, {"i": 3, "a": 0.7}, {"i": 9, "a": 1}, {"i": 4, "a": -0.5}]'
    assert parse_response(raw, 4) == {0: 1.0, 1: None, 3: -0.5}  # 0.7 not allowed, item 9 out of range
    assert parse_response("no json here", 3) == {}
    assert "2. Patriot Act" in build_prompt(["x", "Patriot Act"])


def test_parse_affiliations_group_stands_in_for_party() -> None:
    rows = [["<http://www.wikidata.org/entity/Q2>", '"group"', "<http://www.wikidata.org/entity/Q30>", "", "", ""]]
    assert parse_affiliations(rows)["Q2"]["party"] == "Q30"


def test_bio_parse_response() -> None:
    from packages.scoring.bio_coding import parse_response

    raw = '[{"i": 1, "x": -0.5, "y": 0.25, "party": "Labour"}, {"i": 2, "x": 0.3, "y": null, "party": ""}]'
    assert parse_response(raw, 2) == {0: {"x": -0.5, "y": 0.25, "party": "Labour"}, 1: {"x": None, "y": None, "party": None}}
