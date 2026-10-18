# Polimap — Architecture

> Working name. A platform that maps politicians worldwide, places each one on a multi-axis political spectrum based on **what they say** and **how they vote**, and shows every bill/proposition they sponsored, supported, and voted on — with the evidence behind every claim.

This document is written to be handed to a coding agent in VS Code. Each section is a build spec. Build in the phase order at the bottom.

---

## 1. Goals and non-goals

**Goals**
- One profile per politician: identity, offices held, party history, photo, links.
- Full legislative record: bills sponsored/cosponsored, every recorded vote (yes/no/abstain/absent), ballot props endorsed.
- Spectrum placement on **multiple axes** (not one left–right line), computed two independent ways:
  - **Vote-based** (ideal-point estimation from roll calls)
  - **Speech-based** (stances extracted from speeches, statements, posts)
- Every score is explainable: click a score → see the votes and quotes that produced it.
- Country-by-country rollout; the data model is global from day one.

**Non-goals (v1)**
- Real-time social media firehose.
- Predicting future votes.
- Editorial "good/bad" ratings. The product shows positions and evidence, not verdicts.

---

## 2. System overview

```
                ┌──────────────────────────────────────────────┐
                │                 SOURCES                      │
                │ Wikidata/EveryPolitician · Congress.gov ·    │
                │ Voteview · Open States · UK Parliament APIs ·│
                │ Brazil Câmara/Senado · HowTheyVote.eu ·      │
                │ GovInfo (Congressional Record) · Hansard     │
                └───────────────┬──────────────────────────────┘
                                │
                     ┌──────────▼──────────┐
                     │  INGESTION WORKERS  │  one connector per source
                     │  (Python, scheduled)│  → raw JSON to object storage
                     └──────────┬──────────┘
                                │
                     ┌──────────▼──────────┐
                     │   NORMALIZATION     │  map to canonical schema,
                     │   + ENTITY MATCHING │  dedupe people across sources
                     └──────────┬──────────┘
                                │
                ┌───────────────▼────────────────┐
                │   SUPABASE POSTGRES (pgvector) │  canonical store
                └───────┬───────────────┬────────┘
                        │               │
            ┌───────────▼───┐   ┌───────▼────────────┐
            │ VOTE SCORING  │   │ SPEECH ANALYSIS    │
            │ ideal points  │   │ LLM stance coding  │
            │ per chamber   │   │ + embeddings       │
            └───────┬───────┘   └───────┬────────────┘
                    └─────────┬─────────┘
                    ┌─────────▼─────────┐
                    │  SCORE AGGREGATOR │  per-axis placement + confidence
                    └─────────┬─────────┘
                              │
                    ┌─────────▼─────────┐
                    │   PUBLIC API      │  FastAPI, REST, cached
                    └─────────┬─────────┘
                ┌─────────────┴─────────────┐
        ┌───────▼───────┐           ┌───────▼─────────────┐
        │  Web (Next.js)│           │ Mobile (Expo/RN)    │
        └───────────────┘           └──────────────────────┘
```

---

## 3. Tech stack

| Layer | Choice | Why |
|---|---|---|
| Ingestion / ML | Python 3.12, `httpx`, `pydantic`, `polars` | Best ecosystem for scraping, stats, NLP |
| Orchestration | Prefect (or plain cron + `uv run` at first) | Scheduled, retryable jobs per source |
| Database | **Supabase Postgres** (managed PG 16 + `pgvector` + `pg_trgm`) | Relational core, vector search on speeches, fuzzy name matching, no self-hosted DB ops |
| Raw storage | **Supabase Storage** (S3-compatible) | Keep every raw payload for reprocessing; same bucket semantics as S3 |
| Auth | **Supabase Auth** | Admin endpoints (review queue, re-score) and, later, user accounts (follow a politician) |
| API | FastAPI + SQLAlchemy 2 + Alembic, against the Supabase connection string | Typed, fast, auto OpenAPI docs |
| Cache | Redis (self-hosted or a managed add-on) — optional at MVP scale; add when profile/score reads need it | Hot profiles, search results |
| Search | Postgres full-text first; Meilisearch later if needed | Avoid extra infra early |
| Web | Next.js (App Router) + Tailwind + Recharts/D3 | SEO matters for politician pages |
| Mobile | **React Native + Expo**, consuming the same API | One codebase for iOS + Android, shares TypeScript types with the web app |
| LLM | Claude API for stance extraction | Structured output with quotes |
| Infra | Supabase (hosted DB/Storage/Auth) + Fly.io/Railway for the FastAPI service and ingestion workers | Supabase removes the DB/storage ops burden; compute still needs a host |

---

## 4. Repository layout (monorepo)

```
polimap/
├── ARCHITECTURE.md
├── docker-compose.yml          # redis only (DB/storage/auth are Supabase-hosted)
├── .env.example                # SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, DATABASE_URL, etc.
├── packages/
│   ├── core/                   # shared pydantic models, db models, config
│   │   ├── models/             # SQLAlchemy ORM
│   │   ├── schemas/            # Pydantic API/IO schemas
│   │   └── db.py
│   ├── ingest/
│   │   ├── connectors/
│   │   │   ├── base.py         # Connector interface
│   │   │   ├── wikidata.py
│   │   │   ├── us_congress.py  # Congress.gov API
│   │   │   ├── us_voteview.py
│   │   │   ├── us_openstates.py
│   │   │   ├── us_govinfo_record.py   # speeches
│   │   │   ├── uk_parliament.py
│   │   │   ├── br_camara.py
│   │   │   └── eu_howtheyvote.py
│   │   ├── normalize/
│   │   ├── matching/           # entity resolution
│   │   └── flows.py            # scheduled jobs
│   ├── scoring/
│   │   ├── votes/              # ideal-point estimation
│   │   ├── speech/             # LLM stance coding, embeddings
│   │   └── aggregate.py
│   └── api/
│       ├── main.py
│       └── routers/
├── apps/
│   ├── web/                    # Next.js
│   └── mobile/                 # React Native (Expo)
├── migrations/                 # Alembic, run against Supabase's Postgres connection string
└── tests/
```

---

## 5. Data model (canonical schema)

All IDs are UUIDs internally; every row keeps `source_ids` (JSONB) mapping to external IDs (Wikidata QID, bioguide, Open States ID, etc.).

```sql
country (id, iso2, name, legislature_type)

person (
  id, full_name, given_name, family_name, birth_date,
  photo_url, wikidata_qid UNIQUE, source_ids JSONB,
  created_at, updated_at
)

party (id, country_id, name, short_name, wikidata_qid, manifesto_project_id)

body (                         -- a chamber or office type
  id, country_id, name,        -- "US House", "UK House of Commons", "California Senate"
  level                        -- national | state | regional | municipal | supranational
)

term (                         -- a person holding a seat for a period
  id, person_id, body_id, party_id, district,
  start_date, end_date, role   -- member | speaker | minister | head_of_state
)

bill (
  id, body_id, external_id, title, summary, introduced_date,
  status, subjects TEXT[], full_text_url, source_ids JSONB
)

sponsorship (bill_id, person_id, kind)   -- sponsor | cosponsor

ballot_measure (                         -- props / referendums
  id, country_id, jurisdiction, code, title, summary, election_date, result
)

endorsement (person_id, ballot_measure_id, position, source_url, date)
                                          -- position: support | oppose

vote_event (                              -- one roll call
  id, body_id, bill_id NULL, date, question, result, source_ids JSONB
)

vote_cast (
  vote_event_id, person_id, option,       -- yes | no | abstain | absent | paired
  PRIMARY KEY (vote_event_id, person_id)  -- re-ingestion upserts, never duplicates
)

statement (                               -- speeches, press releases, posts
  id, person_id, date, kind,              -- floor_speech | press_release | interview | post
  text, source_url, language,
  embedding VECTOR(1024)
)

stance (                                  -- extracted from statements
  id, person_id, statement_id, axis_id, issue_tag,
  value NUMERIC,                          -- -1.0 .. +1.0 on that axis
  quote TEXT,                             -- exact supporting span, short
  confidence NUMERIC, model_version
)

axis (id, key, label, negative_pole, positive_pole, description)

score (                                   -- append-only history of placements
  id, person_id, axis_id, method,         -- votes | speech | combined
  value, std_error, n_evidence, computed_at, model_version
)
-- No UPDATE, ever: each monthly scoring run INSERTs a new row per (person, axis, method).
-- "Current" score = latest computed_at per (person_id, axis_id, method); indexed for that lookup.
-- This is what makes the says-vs-votes gap plottable over time, not just as a snapshot.
```

Indexes: `vote_cast(person_id)`, `vote_cast(vote_event_id)`, `term(person_id, start_date)`, `statement USING ivfflat (embedding)`, trigram on `person.full_name`, `score(person_id, axis_id, method, computed_at DESC)` for latest-score lookups.

---

## 6. Data sources (rollout order)

Verify each source's current terms, rate limits, and API keys before building its connector.

| Phase | Source | Gives us |
|---|---|---|
| 1 | **Wikidata** (SPARQL) / **EveryPolitician** (OpenSanctions) | Global people, offices held, parties, photos, QIDs |
| 1 | **Congress.gov API** (Library of Congress) | US federal bills, sponsors, actions |
| 1 | **Voteview** CSV downloads | US roll calls + DW-NOMINATE baseline to validate against |
| 1 | **GovInfo API** — Congressional Record | US floor speeches |
| 2 | **Open States API v3** | All 50 US state legislatures: bills, votes, people |
| 2 | **Ballotpedia** / state SoS sites | Ballot props + endorsements (may need scraping or licensing) |
| 3 | **UK Parliament APIs** (Members, Commons Votes, Hansard) | UK MPs, divisions, debates |
| 3 | **Brazil Câmara Dados Abertos** + Senado API | Deputies, proposições, votações, discursos |
| 4 | **HowTheyVote.eu** | European Parliament roll calls |
| 4 | **Manifesto Project** / **Chapel Hill Expert Survey** | Party-level anchors for calibrating scales |

### Connector contract

```python
class Connector(Protocol):
    source_key: str                       # "us_congress"
    def fetch(self, since: datetime) -> Iterator[RawRecord]: ...
    def normalize(self, raw: RawRecord) -> list[CanonicalEntity]: ...
```

Rules:
- Every raw payload is written to object storage at `raw/{source_key}/{yyyy}/{mm}/{dd}/{id}.json` before normalizing.
- Connectors are idempotent: upsert on `(source_key, external_id)`.
- Incremental by default (`since` = last successful run), with a `--full` backfill flag.
- Respect rate limits with a shared token-bucket helper.

---

## 7. Entity resolution

The same person appears in Wikidata, Congress.gov, Voteview, and Open States under different IDs.

1. **Exact join on shared IDs first** (bioguide ↔ Wikidata P1157, Open States ↔ Wikidata, UK Parliament ID ↔ P10428, etc.).
2. **Fallback fuzzy match**: normalized name (trigram) + birth year + body + overlapping term dates. Score ≥ 0.9 auto-merge, 0.7–0.9 goes to a review queue table, < 0.7 new person.
3. Store all mappings in `person.source_ids`. Never delete a mapping; mark superseded.

---

## 8. Scoring

### 8.1 Axes (v1)

| key | negative pole | positive pole |
|---|---|---|
| `economic` | state-directed economy | free market |
| `social` | progressive | traditional |
| `authority` | civil-libertarian | authoritarian |
| `globalism` | nationalist / protectionist | internationalist |
| `environment` | growth-first | climate-first |

Axes are rows in the `axis` table so they can be added later without migrations.

### 8.2 Vote-based scores

- Estimate **ideal points per chamber per session** using a Bayesian IRT model (start with a 1–2 dimensional model; `pymc` or a W-NOMINATE port).
- Validate US House/Senate output against Voteview DW-NOMINATE — correlation should be > 0.9 before trusting the pipeline.
- Dimension 1 from roll calls is mostly **party/coalition**, not pure ideology. Label it honestly in the UI as "voting alignment", and map onto named axes only by **issue-tagged subsets** of votes (e.g. economic bills → `economic` axis), with direction anchored by known party positions (Manifesto Project).
- Scores are **only comparable within a chamber**. Cross-country comparison comes from speech scores and party anchors, never raw vote scores.

### 8.3 Speech-based scores

Pipeline per `statement`:
1. Chunk text (~1,500 tokens), embed, store in `statement.embedding`.
2. Send chunk to the LLM with a strict JSON schema:
   ```json
   {
     "stances": [
       {
         "issue_tag": "minimum_wage",
         "axis": "economic",
         "value": -0.6,
         "quote": "<= 25 words copied verbatim from the input>",
         "confidence": 0.8
       }
     ]
   }
   ```
3. **Validate** every `quote` is an exact substring of the source text; drop any stance that fails.
4. Aggregate per person per axis: confidence-weighted mean, recency-weighted, with a minimum evidence count (e.g. ≥ 8 stances) before a score is shown.

Guardrails:
- Prompt and rubric are versioned (`model_version`); rescoring is a batch job.
- Same rubric for every politician regardless of party. Spot-check with a labeled gold set of ~200 statements across the spectrum and track per-party error.
- Translate non-English text only for display; score in the original language where the model supports it, otherwise translate then score and record that it was translated.

### 8.4 Combined score

```
combined = w_v * vote_score + w_s * speech_score
w_v, w_s proportional to 1 / variance of each estimate
```

Always also expose both component scores. Show a **"says vs. votes" gap** per axis — that gap is the product's most interesting feature, and because `score` rows are append-only (§5), this gap is plottable over time, not just as a current snapshot.

---

## 9. API (FastAPI)

```
GET  /v1/countries
GET  /v1/politicians?country=US&body=us-senate&q=warren&page=1
GET  /v1/politicians/{id}
GET  /v1/politicians/{id}/votes?bill_subject=health&page=1
GET  /v1/politicians/{id}/bills?kind=sponsor
GET  /v1/politicians/{id}/ballot-measures
GET  /v1/politicians/{id}/scores
GET  /v1/politicians/{id}/scores/{axis}/evidence     # votes + quotes behind a score
GET  /v1/bills/{id}
GET  /v1/bills/{id}/votes
GET  /v1/ballot-measures?jurisdiction=CA&year=2026
GET  /v1/map?axis_x=economic&axis_y=social&body=us-house   # scatter data
GET  /v1/compare?ids=a,b,c
```

- Cursor pagination on all list endpoints.
- `GET /v1/politicians/{id}/scores` returns only the latest row per `(axis_id, method)`; a `?history=true` param returns the full append-only series for charting the says-vs-votes gap over time.
- Responses cached in Redis (profile: 1h, scores: until next scoring run) once read volume justifies adding it; not required at MVP scale.
- Read-only public API; admin endpoints (review queue, re-score) behind Supabase Auth (service-role key for the ingestion/scoring jobs, not exposed to clients).

---

## 10. Frontend (web + mobile)

Pages (shared structure across web and mobile; mobile ships these as native screens, not an embedded webview):
- **World map** → click country → chambers → members.
- **Spectrum view**: 2D scatter, pick any two axes, filter by country/body/party; dots link to profiles.
- **Politician profile**:
  - header (photo, office, party, district, term dates)
  - axis bars with vote / speech / combined markers and the says-vs-votes gap
  - "Why this score?" drawer listing supporting votes and quotes with source links
  - tabs: Votes · Sponsored bills · Ballot props · Statements
- **Bill page**: summary, sponsors, vote breakdown by party, link to full text.
- **Compare**: up to 4 politicians side by side.

**Web** (Next.js): static-generate politician pages (ISR) for SEO; revalidate after each ingestion run.

**Mobile** (React Native + Expo, `apps/mobile`): same API client and TypeScript types as the web app where practical; adds "follow a politician" + push notification on new votes/scores (Phase 5, via Supabase Auth for accounts and a push token table). No SEO concerns, so no ISR equivalent — fetch on screen focus with a short-TTL cache.

---

## 11. Operations

- **Schedules**: US federal votes every 6h; state data daily; speeches daily; scoring monthly; full rescoring on model/rubric change.
- **Observability**: per-connector run log table (`ingest_run`: source, started, finished, records, errors). Alert if a source returns 0 records twice in a row.
- **Provenance**: every displayed fact carries `source_url` + `retrieved_at`.
- **Corrections**: public "report an error" form → review queue.
- **Neutrality**: publish methodology page + the scoring rubric + gold-set accuracy per party.

---

## 12. Build phases

**Phase 0 — skeleton (week 1)**
- Monorepo, Supabase project (Postgres+pgvector, Storage, Auth), Alembic migrations for the schema above run against Supabase, FastAPI hello-world, Next.js shell.

**Phase 1 — US Congress MVP**
- Wikidata + Congress.gov + Voteview connectors, entity resolution, profiles with bills and votes.
- Vote-based scoring, validated against DW-NOMINATE.
- Web: search, profile, bill page, 2D spectrum for House/Senate.

**Phase 2 — Speech scoring**
- GovInfo Congressional Record connector, embeddings, LLM stance extraction with quote validation, gold set, combined scores, says-vs-votes gap, evidence drawer.

**Phase 3 — US states + ballot props**
- Open States connector, ballot measures + endorsements, California first.

**Phase 4 — Go international**
- UK, Brazil, European Parliament. Party anchors from Manifesto Project for cross-country calibration.

**Phase 5 — mobile app**
- React Native (Expo) client on the same API: search, profile, spectrum, follow a politician (Supabase Auth), push on new votes/scores.

---

## 13. Conventions for the coding agent

- Python: `uv` for deps, `ruff` + `mypy --strict`, `pytest`. Pydantic v2 everywhere at boundaries.
- Every connector ships with a recorded-fixture test (store a sample raw payload in `tests/fixtures/`).
- No scores without evidence rows: scoring jobs must write the `stance` / vote IDs they used.
- Secrets only via `.env`; never commit keys.
- Keep migrations backward compatible; never edit an applied migration.
