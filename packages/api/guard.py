"""Spam protection for the public forms: a honeypot field, a per-address limit
and a site-wide limit, counted in the database so they hold across workers and
restarts. Addresses are stored only as salted hashes."""
import hashlib

from fastapi import HTTPException, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from packages.core.db import settings


def client_hash(request: Request) -> str:
    # behind the host's proxy the client is the last X-Forwarded-For entry (the one
    # the proxy added); earlier entries are whatever the client sent, so not trusted
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = forwarded.rsplit(",", 1)[-1].strip() or (request.client.host if request.client else "")
    return hashlib.sha256(f"{settings.ip_salt}:{ip}".encode()).hexdigest()[:32]


def check_rate(session: Session, table: str, ip_hash: str, per_ip_hour: int, site_hour: int) -> None:
    """429 when this address, or everyone together, sent too many in the last hour."""
    mine, everyone = session.execute(
        text(f"SELECT count(*) FILTER (WHERE ip_hash = :h), count(*) FROM {table} "  # table is a constant from the caller
             "WHERE created_at > now() - interval '1 hour'"),
        {"h": ip_hash},
    ).one()
    if mine >= per_ip_hour or everyone >= site_hour:
        raise HTTPException(429, "too many submissions, try again later")
