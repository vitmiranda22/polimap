# The API, for any container host (Fly.io, Render, Railway...).
# Needs DATABASE_URL (Supabase, as postgresql+psycopg://...), CORS_ORIGINS (the site's address) and IP_SALT.
FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn[standard]>=0.32" "sqlalchemy>=2.0" "psycopg[binary]>=3.2" \
    "pydantic>=2.9" "pydantic-settings>=2.6" "httpx>=0.27" "pgvector>=0.3" "numpy>=2.0"
COPY packages ./packages
ENV PORT=8080
CMD uvicorn packages.api.main:app --host 0.0.0.0 --port $PORT
