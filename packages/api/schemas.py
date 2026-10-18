from datetime import date
from uuid import UUID

from pydantic import BaseModel


class PoliticianSummary(BaseModel):
    id: UUID
    full_name: str
    photo_url: str | None
    chamber: str | None
    party_name: str | None
    country_name: str | None


class CountryOut(BaseModel):
    iso2: str
    name: str
    continent: str | None = None
    politicians: int
    votes_since: date | None  # earliest recorded vote; None = profiles only
    votes_in: str | None = None  # set when the votes are from a body beyond the country, e.g. "European Parliament"
    has_spectrum: bool
    has_bills: bool


class TermOut(BaseModel):
    office: str
    party_name: str | None
    district: str | None
    start_date: date | None
    end_date: date | None


class StatsOut(BaseModel):
    votes_total: int
    yes: int
    no: int
    missed: int
    first_vote: date | None
    party_line_pct: float | None  # share of recent yes/no votes matching their party's majority
    party_line_votes: int
    bills_sponsored: int
    bills_enacted: int


class PoliticianDetail(PoliticianSummary):
    birth_date: date | None
    wikidata_qid: str | None
    start_date: date | None


class VoteCastOut(BaseModel):
    vote_event_id: UUID
    date: date | None
    question: str | None
    description: str | None
    bill_number: str | None
    result: str | None
    option: str


class BillOut(BaseModel):
    id: UUID
    bill_number: str  # e.g. "HR 5334 (119th)"
    title: str
    introduced_date: date | None
    enacted_date: date | None
    law_number: str | None
    status: str | None
    policy_area: str | None
    url: str | None


class ScoreOut(BaseModel):
    axis: str
    label: str
    negative_pole: str
    positive_pole: str
    value: float
    n_evidence: int | None
    model_version: str


class CompassOut(BaseModel):
    """The one compass every politician is shown on: x -1 Liberal Left .. +1
    Conservative Right, y -1 More Libertarian .. +1 More Authoritarian."""
    x: float | None
    y: float | None
    x_basis: str | None  # how x was measured, in words
    y_basis: str | None
    # where their party label puts them, shown beside their own votes (only when x comes from their votes)
    label_x: float | None = None
    label_y: float | None = None
    label_party: str | None = None


class MapPoint(BaseModel):
    id: UUID
    full_name: str
    party_name: str | None
    x: float
    y: float


class PoliticianListPage(BaseModel):
    items: list[PoliticianSummary]
    next_cursor: str | None = None
