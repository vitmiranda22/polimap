# Polimap

**Where the world's politicians stand, based on how they vote, not what they say.**

Polimap places **748,000 politicians from 218 countries** on one political compass. Placements come from recorded votes in **32 parliaments**, including Brazil's Chamber and Senate and the US Congress back to 1789. Every placement links to the votes behind it.

Free for everyone at **[polimap.wiki](https://polimap.wiki)**.

## Why

Campaigns give us slogans. Every politician also leaves something more honest behind: a record of votes, bills and laws. Polimap turns that record into a position you can check. It shows positions and evidence, never "good" or "bad" verdicts.

## How it works

- **Ingestion.** One connector per source turns official parliament data into a single global schema: people, offices, parties, bills and every recorded vote. Sources include the US Congress and Voteview, the UK Commons, the European Parliament, Brazil's Câmara, Senado and electoral court (TSE), and parliaments across Europe and the Americas, with Wikidata and Wikipedia for identities and bios worldwide.
- **Matching.** Entity resolution links the same person across sources, so one politician has one profile.
- **Scoring.** Ideal-point estimation from roll-call votes places each legislator within their chamber. A validation script checks the method against Voteview's DW-NOMINATE scores for the US Congress before it is trusted elsewhere.
- **Evidence.** Every score is explainable: open a placement and see the votes that produced it.
- **Freshness.** A monthly run refreshes recent votes; heavy queries are precomputed so pages stay fast on the live database.

## Tech

| Layer | Stack |
|---|---|
| Ingestion and scoring | Python 3.12, httpx, pydantic, NumPy |
| Database | Supabase Postgres (pg_trgm for fuzzy name matching), Alembic migrations |
| API | FastAPI, SQLAlchemy 2 |
| Web | Next.js, Tailwind |
| Mobile | React Native with Expo |

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full design: data model, sources, entity resolution and scoring.

## Run it locally

Prerequisites: a [Supabase](https://supabase.com) project, Python 3.12+ with [`uv`](https://docs.astral.sh/uv/), and Node 20+.

```bash
cp .env.example .env   # fill in your Supabase project's URL, keys, and DATABASE_URL
uv sync
uv run alembic upgrade head
uv run uvicorn packages.api.main:app --reload
```

API runs at http://localhost:8000, health check at `/health`.

```bash
cd apps/web
npm install
npm run dev
```

Web runs at http://localhost:3000.

```bash
cd apps/mobile
npx expo start
```

Tests:

```bash
uv run pytest
```

## Author

Built by **Vitor Silva Miranda**, a Brazilian in San Francisco who watches two democracies at once. Founder of [Vlai](https://vlai.us). [LinkedIn](https://www.linkedin.com/in/vitor-miranda-2541a3386/)
