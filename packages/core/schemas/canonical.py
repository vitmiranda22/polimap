from datetime import date as date_

from pydantic import BaseModel


class CanonicalPerson(BaseModel):
    full_name: str
    wikidata_qid: str
    birth_date: date_ | None = None
    photo_url: str | None = None
    source_ids: dict[str, str] = {}


class CanonicalParty(BaseModel):
    name: str
    wikidata_qid: str | None = None


class CanonicalBill(BaseModel):
    external_id: str  # e.g. "hr1234-119"
    chamber: str = "House"  # chamber of origin: House | Senate
    congress: int | None = None
    title: str
    summary: str | None = None
    introduced_date: date_ | None = None
    enacted_date: date_ | None = None  # set when the bill became law
    status: str | None = None  # latest action text
    subjects: list[str] = []
    full_text_url: str | None = None
    source_ids: dict[str, str] = {}


class CanonicalSponsorship(BaseModel):
    bill_external_id: str
    person_bioguide_id: str
    kind: str  # sponsor | cosponsor


class CanonicalTerm(BaseModel):
    person_bioguide_id: str | None = None  # presidents/VPs who never sat in Congress have none
    chamber: str  # House | Senate | Executive
    role: str = "member"  # member | head_of_state | vice_president
    party_name: str | None = None
    start_date: date_ | None = None
    end_date: date_ | None = None  # None means still serving (or unknown)


class CanonicalVoteEvent(BaseModel):
    external_id: str  # e.g. "H119-1", or a Câmara votação id
    chamber: str  # House | Senate | BR Chamber
    congress: int | None = None  # US only
    roll_number: int | None = None  # US only
    date: date_ | None = None
    question: str | None = None  # the procedural step, e.g. "On Passage"
    description: str | None = None  # what the vote was about, e.g. "Adopting the Rules of the House..."
    result: str | None = None
    bill_external_id: str | None = None


class CanonicalVoteCast(BaseModel):
    vote_event_external_id: str
    person_bioguide_id: str | None  # None for the President, who has no bioguide ID
    president: bool = False
    option: str  # yes | no | abstain | absent  (Voteview has no "paired" cast code)
