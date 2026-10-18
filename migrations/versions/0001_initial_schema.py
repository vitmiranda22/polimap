"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-10-16

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    op.create_table(
        "country",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("iso2", sa.String(), nullable=False, unique=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("legislature_type", sa.String(), nullable=True),
    )

    op.create_table(
        "person",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("full_name", sa.String(), nullable=False),
        sa.Column("given_name", sa.String(), nullable=True),
        sa.Column("family_name", sa.String(), nullable=True),
        sa.Column("birth_date", sa.Date(), nullable=True),
        sa.Column("photo_url", sa.String(), nullable=True),
        sa.Column("wikidata_qid", sa.String(), nullable=True, unique=True),
        sa.Column("source_ids", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.execute(
        "CREATE INDEX ix_person_full_name_trgm ON person USING gin (full_name gin_trgm_ops)"
    )

    op.create_table(
        "party",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("country_id", sa.Uuid(), sa.ForeignKey("country.id"), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("short_name", sa.String(), nullable=True),
        sa.Column("wikidata_qid", sa.String(), nullable=True),
        sa.Column("manifesto_project_id", sa.String(), nullable=True),
    )

    op.create_table(
        "body",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("country_id", sa.Uuid(), sa.ForeignKey("country.id"), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("level", sa.String(), nullable=False),
    )

    op.create_table(
        "term",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("person_id", sa.Uuid(), sa.ForeignKey("person.id"), nullable=False),
        sa.Column("body_id", sa.Uuid(), sa.ForeignKey("body.id"), nullable=False),
        sa.Column("party_id", sa.Uuid(), sa.ForeignKey("party.id"), nullable=True),
        sa.Column("district", sa.String(), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("role", sa.String(), nullable=False),
    )
    op.create_index("ix_term_person_start", "term", ["person_id", "start_date"])

    op.create_table(
        "bill",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("body_id", sa.Uuid(), sa.ForeignKey("body.id"), nullable=False),
        sa.Column("external_id", sa.String(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("introduced_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(), nullable=True),
        sa.Column("subjects", postgresql.ARRAY(sa.Text()), server_default="{}"),
        sa.Column("full_text_url", sa.String(), nullable=True),
        sa.Column("source_ids", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.UniqueConstraint("body_id", "external_id"),
    )

    op.create_table(
        "sponsorship",
        sa.Column("bill_id", sa.Uuid(), sa.ForeignKey("bill.id"), primary_key=True),
        sa.Column("person_id", sa.Uuid(), sa.ForeignKey("person.id"), primary_key=True),
        sa.Column("kind", sa.String(), primary_key=True),
    )

    op.create_table(
        "ballot_measure",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("country_id", sa.Uuid(), sa.ForeignKey("country.id"), nullable=False),
        sa.Column("jurisdiction", sa.String(), nullable=False),
        sa.Column("code", sa.String(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("election_date", sa.Date(), nullable=True),
        sa.Column("result", sa.String(), nullable=True),
    )

    op.create_table(
        "endorsement",
        sa.Column("person_id", sa.Uuid(), sa.ForeignKey("person.id"), primary_key=True),
        sa.Column(
            "ballot_measure_id",
            sa.Uuid(),
            sa.ForeignKey("ballot_measure.id"),
            primary_key=True,
        ),
        sa.Column("position", sa.String(), nullable=False),
        sa.Column("source_url", sa.String(), nullable=True),
        sa.Column("date", sa.Date(), nullable=True),
    )

    op.create_table(
        "vote_event",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("body_id", sa.Uuid(), sa.ForeignKey("body.id"), nullable=False),
        sa.Column("bill_id", sa.Uuid(), sa.ForeignKey("bill.id"), nullable=True),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("question", sa.Text(), nullable=True),
        sa.Column("result", sa.String(), nullable=True),
        sa.Column("source_ids", postgresql.JSONB(), nullable=False, server_default="{}"),
    )

    op.create_table(
        "vote_cast",
        sa.Column("vote_event_id", sa.Uuid(), sa.ForeignKey("vote_event.id"), primary_key=True),
        sa.Column("person_id", sa.Uuid(), sa.ForeignKey("person.id"), primary_key=True),
        sa.Column("option", sa.String(), nullable=False),
    )
    op.create_index("ix_vote_cast_person", "vote_cast", ["person_id"])
    op.create_index("ix_vote_cast_event", "vote_cast", ["vote_event_id"])

    op.create_table(
        "statement",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("person_id", sa.Uuid(), sa.ForeignKey("person.id"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("source_url", sa.String(), nullable=True),
        sa.Column("language", sa.String(), nullable=True),
        sa.Column("embedding", Vector(1024), nullable=True),
    )
    op.execute(
        "CREATE INDEX ix_statement_embedding ON statement "
        "USING ivfflat (embedding vector_cosine_ops)"
    )

    op.create_table(
        "axis",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("key", sa.String(), nullable=False, unique=True),
        sa.Column("label", sa.String(), nullable=False),
        sa.Column("negative_pole", sa.String(), nullable=False),
        sa.Column("positive_pole", sa.String(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
    )

    op.create_table(
        "stance",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("person_id", sa.Uuid(), sa.ForeignKey("person.id"), nullable=False),
        sa.Column("statement_id", sa.Uuid(), sa.ForeignKey("statement.id"), nullable=False),
        sa.Column("axis_id", sa.Uuid(), sa.ForeignKey("axis.id"), nullable=False),
        sa.Column("issue_tag", sa.String(), nullable=True),
        sa.Column("value", sa.Numeric(), nullable=False),
        sa.Column("quote", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Numeric(), nullable=True),
        sa.Column("model_version", sa.String(), nullable=False),
    )

    op.create_table(
        "score",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("person_id", sa.Uuid(), sa.ForeignKey("person.id"), nullable=False),
        sa.Column("axis_id", sa.Uuid(), sa.ForeignKey("axis.id"), nullable=False),
        sa.Column("method", sa.String(), nullable=False),
        sa.Column("value", sa.Numeric(), nullable=False),
        sa.Column("std_error", sa.Numeric(), nullable=True),
        sa.Column("n_evidence", sa.Integer(), nullable=True),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("model_version", sa.String(), nullable=False),
    )
    op.create_index(
        "ix_score_latest_lookup",
        "score",
        ["person_id", "axis_id", "method", sa.text("computed_at DESC")],
    )


def downgrade() -> None:
    op.drop_table("score")
    op.drop_table("stance")
    op.drop_table("axis")
    op.drop_table("statement")
    op.drop_table("vote_cast")
    op.drop_table("vote_event")
    op.drop_table("endorsement")
    op.drop_table("ballot_measure")
    op.drop_table("sponsorship")
    op.drop_table("bill")
    op.drop_table("term")
    op.drop_table("body")
    op.drop_table("party")
    op.drop_table("person")
    op.drop_table("country")
