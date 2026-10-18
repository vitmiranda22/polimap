from datetime import date

from packages.ingest.connectors.wikidata_world import parse_people, slice_suffixes


def test_slice_suffixes() -> None:
    assert slice_suffixes(2_000) == [""]  # small country: one query
    assert slice_suffixes(15_184) == [str(i) for i in range(10)]  # ~1.5k per slice
    big = slice_suffixes(102_250)  # US
    assert len(big) == 100 and big[0] == "00" and big[-1] == "99"

E = "<http://www.wikidata.org/entity/{}>"
DOB = '"{}"^^<http://www.w3.org/2001/XMLSchema#dateTime>'
IMG = "<http://commons.wikimedia.org/wiki/Special:FilePath/X.jpg>"


def test_parse_people_edge_cases() -> None:
    rows = [
        [E.format("Q1"), '"Bob \\"Bobby\\" Lee"@en', '"Bob Lee"@mul', DOB.format("1950-02-03T00:00:00Z"), IMG],
        [E.format("Q1"), '"Bob \\"Bobby\\" Lee"@en', '"Bob Lee"@mul', DOB.format("1951-01-01T00:00:00Z"), ""],
        [E.format("Q2"), "", '"Ana Souza"@mul', "<http://www.wikidata.org/.well-known/genid/abc>", ""],
        [E.format("Q3"), "", "", DOB.format("1900-01-01T00:00:00Z"), ""],
        [E.format("Q4"), '"Cicero"@en', "", DOB.format("-0105-01-03T00:00:00Z"), ""],
    ]
    people, returned = parse_people(rows)
    by_qid = {p.wikidata_qid: p for p in people}

    assert returned == 4  # Q3 has no name but still counts toward the completeness check
    assert set(by_qid) == {"Q1", "Q2", "Q4"}
    assert by_qid["Q1"].full_name == 'Bob "Bobby" Lee'
    assert by_qid["Q1"].birth_date == date(1950, 2, 3)  # first row wins
    assert by_qid["Q1"].photo_url == "http://commons.wikimedia.org/wiki/Special:FilePath/X.jpg"
    assert by_qid["Q2"].full_name == "Ana Souza"  # mul fallback
    assert by_qid["Q2"].birth_date is None  # "unknown value" blank node
    assert by_qid["Q2"].photo_url is None
    assert by_qid["Q4"].birth_date is None  # BCE date not representable
