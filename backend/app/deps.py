import hashlib
from collections.abc import AsyncGenerator

import redis.asyncio as aioredis
from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import SessionLocal

_redis_pool: aioredis.Redis | None = None


def get_redis_pool() -> aioredis.Redis:
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis_pool


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        yield session


async def get_redis() -> aioredis.Redis:
    return get_redis_pool()


def make_reporter_hash(request: Request, cu_id: str | None) -> str:
    """
    Return a stable anonymous fingerprint for rate-limiting.

    Combines the /24 IP subnet (tolerates NAT/CGNAT) with the cu_id cookie
    and a server-side salt. Not reversible to PII.
    """
    ip = request.client.host if request.client else "unknown"
    ip_prefix = ".".join(ip.split(".")[:3])
    cookie_part = cu_id or "no-cookie"
    raw = f"{cookie_part}:{ip_prefix}:{settings.REPORTER_SALT}"
    return hashlib.sha256(raw.encode()).hexdigest()[:32]
