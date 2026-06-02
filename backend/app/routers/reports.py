import json
import uuid

import redis.asyncio as aioredis
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.deps import get_db, get_redis, make_reporter_hash
from app.models import Pincode, Report
from app.schemas import ReportAccepted, ReportCreate, ok

router = APIRouter(prefix="/reports", tags=["reports"])

RATE_LIMIT_TTL = settings.RATE_LIMIT_MINUTES * 60


@router.post("", status_code=201)
async def submit_report(
    body: ReportCreate,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    cu_id: str | None = Cookie(default=None),
) -> dict:
    # 1. Validate pincode
    pincode_row = await db.get(Pincode, body.pincode)
    if pincode_row is None:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "PINCODE_NOT_FOUND",
                "message": f"Pincode {body.pincode} not in our database",
            },
        )

    # 2. Resolve cu_id before computing the rate-limit hash.
    # Generating the UUID here (before the Redis SET) means the same key is used
    # for both the hash and the cookie, so the limit fires on the second request.
    if cu_id:
        effective_cu_id = cu_id
        set_cookie = False
    else:
        effective_cu_id = str(uuid.uuid4())
        set_cookie = True

    # 3. Rate-limit check (Redis NX key, expires after cooldown window).
    reporter_hash = make_reporter_hash(request, effective_cu_id)
    rl_key = f"rl:{reporter_hash}:{body.type}"

    was_set = await redis.set(rl_key, 1, nx=True, ex=RATE_LIMIT_TTL)
    if not was_set:
        ttl = await redis.ttl(rl_key)
        raise HTTPException(
            status_code=429,
            detail={
                "error": "RATE_LIMITED",
                "message": f"One {body.type} report per {settings.RATE_LIMIT_MINUTES} minutes.",
                "retry_after": ttl,
            },
        )

    # 4. Persist report.
    report = Report(
        pincode=body.pincode,
        type=body.type,
        reason=body.reason,
        reporter_hash=reporter_hash,
        source="web",
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)

    # 5. Set cu_id cookie for new visitors.
    if set_cookie:
        response.set_cookie(
            key="cu_id",
            value=effective_cu_id,
            max_age=60 * 60 * 24 * 365 * 2,  # 2 years
            httponly=True,
            samesite="lax",
        )

    # 6. Publish to Redis for SSE subscribers.
    event_payload = json.dumps(
        {
            "event": "report",
            "pincode": report.pincode,
            "area": pincode_row.area_name,
            "district": pincode_row.district,
            "type": report.type,
            "reason": report.reason,
            "at": report.created_at.isoformat(),
        }
    )
    await redis.publish(f"reports:{pincode_row.district}", event_payload)
    await redis.publish("reports:all", event_payload)

    return ok(
        ReportAccepted(id=report.id, cooldown_seconds=RATE_LIMIT_TTL).model_dump(),
        updated_at=report.created_at,
    )
