from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from packages.api.routers import countries, politicians, spectrum

app = FastAPI(title="Polimap API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(countries.router)
app.include_router(spectrum.router)
app.include_router(politicians.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
