from fastapi.testclient import TestClient

from packages.api.main import app
from packages.ingest.connectors.wikidata_lookup import classify, match_people, name_tokens, qid_from_link, same_person

client = TestClient(app)


def _cand(qid, human=True, politician=True, office=False, countries=("Q155",), label="X"):
    return {"qid": qid, "label": label, "human": human, "politician": politician, "office": office,
            "countries": list(countries), "positions": [], "birth": None}


COUNTRIES = {"Q155": ("BR", "Brazil"), "Q29": ("ES", "Spain")}


def test_qid_from_wikidata_links() -> None:
    assert qid_from_link("https://www.wikidata.org/wiki/Q56350595") == "Q56350595"
    assert qid_from_link("wikidata.org/wiki/Special:EntityPage/Q42") == "Q42"
    assert qid_from_link("https://example.com/Q42") is None
    assert qid_from_link(None) is None


def test_classify_outcomes() -> None:
    assert classify(None, [], COUNTRIES, set()) == ("not_found", None)
    assert classify(None, [_cand("Q1", politician=False)], COUNTRIES, set())[0] == "not_politician"
    # an office alone (bishop, newsroom editor) is for review, not a match
    assert classify(None, [_cand("Q1", politician=False, office=True)], COUNTRIES, set())[0] == "office_holder"
    assert classify(None, [_cand("Q1")], COUNTRIES, set())[0] == "found"
    assert classify(None, [_cand("Q1")], COUNTRIES, {"Q1"})[0] == "listed"
    two = [_cand("Q1"), _cand("Q2", countries=("Q29",))]
    assert classify(None, two, COUNTRIES, set()) == ("ambiguous", None)
    assert classify("Spain", two, COUNTRIES, set())[1]["qid"] == "Q2"  # the country narrows it
    assert classify("es", two, COUNTRIES, set())[1]["qid"] == "Q2"  # ISO code works too
    assert classify("Brasil", two, COUNTRIES, set())[0] == "ambiguous"  # unknown spelling rules nobody out


def test_name_matching_rules() -> None:
    assert name_tokens("Pedro Sánchez Pérez-Castejón") == ["pedro", "sanchez", "perez", "castejon"]
    assert name_tokens("Marta Rivera de la Cruz") == ["marta", "rivera", "cruz"]
    assert same_person("Pedro Sánchez Pérez-Castejón", "Pedro Sánchez")
    assert not same_person("Pedro Sánchez", "Pablo Sánchez")  # first names must agree
    assert not same_person("Pedro", "Pedro Sánchez")  # one word is never enough


def test_match_people_only_takes_clear_matches() -> None:
    holders = {
        "Q1": ({"Yolanda Díaz"}, "1971-05-06"),
        "Q2": ({"Pedro Sánchez", "Pedro Sánchez Pérez-Castejón"}, None),
        "Q3": ({"Pedro Sánchez Martínez"}, None),
        "Q4": ({"Luís de Toledo Piza e Almeida"}, "1857-08-18"),
        "Q5": ({"Ana Pastor"}, None), "Q6": ({"Ana Pastor Julián"}, None),
    }
    people = [
        ("a", "Yolanda Díaz Pérez", None),
        ("b", "Pedro Sánchez Pérez-Castejón", None),  # two fit; the full-name alias decides
        ("c", "Luis Piza", None),  # too little of a long name, no birthday to back it up
        ("d", "Yolanda Díaz", "1980-01-01"),  # birthdays disagree
    ]
    assert match_people(people, holders) == {"a": "Q1", "b": "Q2"}
    assert match_people([("c", "Luis Piza", "1857-08-18")], holders) == {"c": "Q4"}
    # two records claiming the same person are both left alone
    assert match_people([("x", "Ana Pastor Julián", None), ("y", "Ana Pastor Julián", None)], holders) == {}


def test_forms_validate_and_trap_bots() -> None:
    assert client.post("/v1/suggestions", json={"name": "ab"}).status_code == 422
    assert client.post("/v1/suggestions", json={"name": "x" * 151}).status_code == 422
    assert client.post("/v1/reports", json={"message": "bad"}).status_code == 422
    # a filled honeypot looks accepted but stops before the database
    assert client.post("/v1/suggestions", json={"name": "Spam Bot", "website": "http://spam"}).status_code == 201
    assert client.post("/v1/reports", json={"message": "buy cheap pills", "website": "x"}).status_code == 201


def test_public_reads_are_cacheable_and_writes_are_not() -> None:
    write = client.post("/v1/suggestions", json={"name": "ab"})  # rejected before the database
    assert "cache-control" not in write.headers
    assert "cache-control" not in client.get("/health").headers
