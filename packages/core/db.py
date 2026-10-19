from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str  # local Docker Postgres while building, Supabase once deployed; see .env.example
    redis_url: str = ""  # optional, unset until a cache is needed (ARCHITECTURE.md §3)
    # importers stop before this size; 450 protects Supabase's 500 MB free tier, 0 = no limit (local)
    db_size_limit_mb: int = 450

    congress_gov_api_key: str = ""
    govinfo_api_key: str = ""
    open_states_api_key: str = ""
    anthropic_api_key: str = ""
    theyvoteforyou_api_key: str = ""  # free, from theyvoteforyou.org.au; Australia's votes are skipped without it
    cors_origins: str = "http://localhost:3000"  # comma-separated site addresses allowed to call the API
    supabase_database_url: str = ""  # the live database, once deployed; reader submissions are pulled from it
    ip_salt: str = "polimap-dev"  # salts the stored hashes of form senders' addresses; set a random one when deployed


settings = Settings()
engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session() -> Session:
    return SessionLocal()
