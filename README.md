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

## Going live

1. **Code on GitHub**: `gh auth login`, then create the repository and `git push -u origin main`.
2. **Database**: create the Supabase project (the data is ~800 MB, over the free tier's 500 MB, so the Pro plan),
   put its **session pooler** connection string in `.env` as `SUPABASE_DATABASE_URL` (the direct `db.<project>.supabase.co` address is IPv6-only), run `.venv\Scripts\alembic upgrade head`
   against it once (set `DATABASE_URL` to it for that command), then `scripts\deploy_to_supabase.bat`.
3. **API**: deploy the `Dockerfile` (Fly.io, Render or Railway) with
   `DATABASE_URL` = the same pooler URL written as `postgresql+psycopg://...`,
   `CORS_ORIGINS` = the site's address, `IP_SALT` = any long random text. Check `<api address>/health`.
4. **Website**: import `apps/web` into Vercel with `NEXT_PUBLIC_API_URL` = the API's address and
   `NEXT_PUBLIC_SITE_URL` = the domain. The build reads the API (sitemaps), so deploy the API first.
5. **Domain**: buy it, point it at Vercel, then update `CORS_ORIGINS` and `NEXT_PUBLIC_SITE_URL` to it.
6. **Every month**: the scheduled `scripts\monthly_update.bat` keeps updating the local database (pulling the
   live site's reports and suggestions first); read `reports\review-<date>.md`, approve or reject, then run
   `scripts\deploy_to_supabase.bat` to publish.
7. **Mobile app** (optional): set `EXPO_PUBLIC_API_URL` and `EXPO_PUBLIC_SITE_URL`, then build with EAS.
