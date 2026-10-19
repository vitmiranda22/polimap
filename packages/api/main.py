from fastapi import FastAPI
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

app.include_router(countries.router)
app.include_router(spectrum.router)
app.include_router(politicians.router)
app.include_router(reports.router)
app.include_router(suggestions.router)
app.include_router(sitemap.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
