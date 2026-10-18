import uuid
from datetime import date as date_
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import ARRAY, Date, DateTime, ForeignKey, Numeric, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from packages.core.models.base import Base, Timestamped, UUIDPK


class Country(Base, UUIDPK):
    __tablename__ = "country"

    iso2: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    legislature_type: Mapped[str | None]
    continent: Mapped[str | None]  # Africa | Americas | Asia | Europe | Oceania (Wikidata P30)


class Person(Base, UUIDPK, Timestamped):
    __tablename__ = "person"

    full_name: Mapped[str]
    given_name: Mapped[str | None]
    family_name: Mapped[str | None]
    birth_date: Mapped[date_ | None] = mapped_column(Date)
    photo_url: Mapped[str | None]
    wikidata_qid: Mapped[str | None] = mapped_column(unique=True)
    source_ids: Mapped[dict] = mapped_column(JSONB, default=dict)
    country_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("country.id"))
    party_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("party.id"))  # current party (Wikidata)
    office: Mapped[str | None] = mapped_column(Text)  # most recent office (Wikidata)
    gender: Mapped[str | None] = mapped_column(Text)  # female | male | other (Wikidata P21)


class Party(Base, UUIDPK):
    __tablename__ = "party"

    country_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("country.id"))
    name: Mapped[str]
    short_name: Mapped[str | None]
    wikidata_qid: Mapped[str | None]
    manifesto_project_id: Mapped[str | None]
    position: Mapped[float | None] = mapped_column(Numeric)  # -1 left .. +1 right
    position_basis: Mapped[str | None] = mapped_column(Text)
    authority: Mapped[float | None] = mapped_column(Numeric)  # -1 libertarian .. +1 authoritarian


class Body(Base, UUIDPK):
    __tablename__ = "body"

    country_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("country.id"))
    name: Mapped[str]
    level: Mapped[str]  # national | state | regional | municipal | supranational


class Term(Base, UUIDPK):
    __tablename__ = "term"

    person_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("person.id"))
    body_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("body.id"))
    party_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("party.id"))
    district: Mapped[str | None]
    start_date: Mapped[date_ | None] = mapped_column(Date)
    end_date: Mapped[date_ | None] = mapped_column(Date)
    role: Mapped[str]  # member | speaker | minister | head_of_state


class Bill(Base, UUIDPK):
    __tablename__ = "bill"

    body_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("body.id"))
    external_id: Mapped[str]
    title: Mapped[str]
    summary: Mapped[str | None] = mapped_column(Text)
    introduced_date: Mapped[date_ | None] = mapped_column(Date)
    enacted_date: Mapped[date_ | None] = mapped_column(Date)
    status: Mapped[str | None]
    subjects: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    full_text_url: Mapped[str | None]
    source_ids: Mapped[dict] = mapped_column(JSONB, default=dict)

    __table_args__ = (UniqueConstraint("body_id", "external_id"),)


class Sponsorship(Base):
    __tablename__ = "sponsorship"

    bill_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bill.id"), primary_key=True)
    person_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("person.id"), primary_key=True)
    kind: Mapped[str] = mapped_column(primary_key=True)  # sponsor | cosponsor


class BallotMeasure(Base, UUIDPK):
    __tablename__ = "ballot_measure"

    country_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("country.id"))
    jurisdiction: Mapped[str]
    code: Mapped[str]
    title: Mapped[str]
    summary: Mapped[str | None] = mapped_column(Text)
    election_date: Mapped[date_ | None] = mapped_column(Date)
    result: Mapped[str | None]


class Endorsement(Base):
    __tablename__ = "endorsement"

    person_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("person.id"), primary_key=True)
    ballot_measure_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ballot_measure.id"), primary_key=True
    )
    position: Mapped[str]  # support | oppose
    source_url: Mapped[str | None]
    date: Mapped[date_ | None] = mapped_column(Date)


class VoteEvent(Base, UUIDPK):
    __tablename__ = "vote_event"

    body_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("body.id"))
    bill_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bill.id"))
    date: Mapped[date_] = mapped_column(Date)
    question: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    result: Mapped[str | None]
    source_ids: Mapped[dict] = mapped_column(JSONB, default=dict)


class VoteCast(Base):
    __tablename__ = "vote_cast"

    vote_event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vote_event.id"), primary_key=True
    )
    person_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("person.id"), primary_key=True)
    option: Mapped[str]  # yes | no | abstain | absent | paired


class Statement(Base, UUIDPK):
    __tablename__ = "statement"

    person_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("person.id"))
    date: Mapped[date_] = mapped_column(Date)
    kind: Mapped[str]  # floor_speech | press_release | interview | post
    text: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str | None]
    language: Mapped[str | None]
    embedding: Mapped[list[float] | None] = mapped_column(Vector(1024))


class Axis(Base, UUIDPK):
    __tablename__ = "axis"

    key: Mapped[str] = mapped_column(unique=True)
    label: Mapped[str]
    negative_pole: Mapped[str]
    positive_pole: Mapped[str]
    description: Mapped[str | None] = mapped_column(Text)


class Stance(Base, UUIDPK):
    __tablename__ = "stance"

    person_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("person.id"))
    statement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("statement.id"))
    axis_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("axis.id"))
    issue_tag: Mapped[str | None]
    value: Mapped[float] = mapped_column(Numeric)
    quote: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float | None] = mapped_column(Numeric)
    model_version: Mapped[str]


class TextCoding(Base):
    """What a YES vote on a roll call (or signing a law) means for government
    control, coded once per distinct text (md5 of the description or title)."""

    __tablename__ = "text_coding"

    text_md5: Mapped[str] = mapped_column(Text, primary_key=True)
    authority: Mapped[float | None] = mapped_column(Numeric)  # -1 less .. +1 more control; None = not about it
    model_version: Mapped[str]
    coded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Score(Base, UUIDPK):
    """Append-only: a scoring run INSERTs new rows, never UPDATEs. 'Current'
    score = latest computed_at per (person_id, axis_id, method); see the index
    below, which backs that lookup and the says-vs-votes history view.
    """

    __tablename__ = "score"

    person_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("person.id"))
    axis_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("axis.id"))
    method: Mapped[str]  # votes | speech | combined
    value: Mapped[float] = mapped_column(Numeric)
    std_error: Mapped[float | None] = mapped_column(Numeric)
    n_evidence: Mapped[int | None]
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    model_version: Mapped[str]
