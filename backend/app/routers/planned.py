from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db
from app.models import PlannedOutage
from app.schemas import PlannedOutageOut, ok

router = APIRouter(prefix="/planned", tags=["planned"])


@router.get("")
async def list_planned_outages(
    district: str | None = Query(default=None),
    days_ahead: int = Query(default=7, ge=1, le=30),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Return upcoming planned outages.

    Optionally filter by district. Default: next 7 days.
    """
    now = datetime.now(tz=UTC)
    until = now + timedelta(days=days_ahead)

    q = select(PlannedOutage).where(
        PlannedOutage.start_time >= now,
        PlannedOutage.start_time <= until,
    )
    if district:
        q = q.where(PlannedOutage.district == district)

    q = q.order_by(PlannedOutage.start_time)
    result = await db.execute(q)
    rows = result.scalars().all()

    data = [
        PlannedOutageOut(
            id=r.id,
            discom=r.discom,
            district=r.district,
            affected_areas=r.affected_areas,
            pincodes=r.pincodes,
            start_time=r.start_time,
            end_time=r.end_time,
            reason=r.reason,
            source_url=r.source_url,
        ).model_dump()
        for r in rows
    ]

    return ok(data, updated_at=datetime.now(UTC))
