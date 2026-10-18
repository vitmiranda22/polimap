# Polimap

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full design. This is the Phase 0 skeleton.

## Prerequisites

- A [Supabase](https://supabase.com) project (Postgres+pgvector, Storage, Auth — see ARCHITECTURE.md §3)
- Python 3.12+ and [`uv`](https://docs.astral.sh/uv/)
- Node 20+

## Setup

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

## Tests

```bash
uv run pytest
```
