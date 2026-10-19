from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from packages.api.routers import countries, politicians, reports, sitemap, spectrum, suggestions
from packages.core.db import settings

app = FastAPI(title="Polimap API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins.split(","),  # the site's address(es); set CORS_ORIGINS when deployed
    allow_methods=["GET", "POST"],  # POST: error reports, suggestions
    allow_headers=["Content-Type"],
)



@app.middleware("http")
async def cache_public_reads(request: Request, call_next):
    """The data changes once a month: browsers keep reads 10 minutes, a CDN a day
    (and may serve the old copy a day more while it refreshes)."""
    response = await call_next(request)
    if request.method == "GET" and request.url.path.startswith("/v1/") and response.status_code == 200:
        response.headers.setdefault("Cache-Control", "public, max-age=600, s-maxage=86400, stale-while-revalidate=86400")
    return response


app.include_router(countries.router)
app.include_router(spectrum.router)
app.include_router(politicians.router)
app.include_router(reports.router)
app.include_router(suggestions.router)
app.include_router(sitemap.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
