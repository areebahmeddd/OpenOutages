from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db
from app.models import DistrictHealth, Pincode
from app.schemas import DailyUptimeRow, HistoryOut, ok

router = APIRouter(prefix="/history", tags=["history"])


def _uptime_pct(available: int, outage: int) -> float:
    total = available + outage
    if total == 0:
        return 100.0  # no data: treat as 100% available
    return round(available / total * 100, 2)


@router.get("/pincode/{pincode}")
async def pincode_history(
    pincode: str,
    days: int = Query(default=30, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
) -> dict:
    pc = await db.get(Pincode, pincode)
    if pc is None:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "PINCODE_NOT_FOUND",
                "message": f"Pincode {pincode} not found",
            },
        )

    since = datetime.now(tz=UTC) - timedelta(days=days)

    # Aggregate by calendar day in IST (UTC+5:30).
    result = await db.execute(
        text("""
            SELECT
                (created_at AT TIME ZONE 'Asia/Kolkata')::date AS day,
                COUNT(*) FILTER (WHERE type = 'AVAILABLE')     AS available_reports,
                COUNT(*) FILTER (WHERE type = 'OUTAGE')        AS outage_reports
            FROM reports
            WHERE pincode = :pincode
              AND created_at >= :since
            GROUP BY 1
            ORDER BY 1
        """),
        {"pincode": pincode, "since": since},
    )
    rows = result.fetchall()

    history_rows = [
        DailyUptimeRow(
            day=str(r.day),
            available_reports=r.available_reports,
            outage_reports=r.outage_reports,
            uptime_pct=_uptime_pct(r.available_reports, r.outage_reports),
        )
        for r in rows
    ]

    return ok(
        HistoryOut(scope=f"{pc.area_name} ({pincode})", days=days, rows=history_rows).model_dump()
    )


@router.get("/district/{district}")
async def district_history(
    district: str,
    days: int = Query(default=30, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
) -> dict:
    dh = await db.get(DistrictHealth, district)
    if dh is None:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "DISTRICT_NOT_FOUND",
                "message": f"District '{district}' not found",
            },
        )

    since = datetime.now(tz=UTC) - timedelta(days=days)

    result = await db.execute(
        text("""
            SELECT
                (r.created_at AT TIME ZONE 'Asia/Kolkata')::date AS day,
                COUNT(*) FILTER (WHERE r.type = 'AVAILABLE')     AS available_reports,
                COUNT(*) FILTER (WHERE r.type = 'OUTAGE')        AS outage_reports
            FROM reports r
            JOIN pincodes p ON p.pincode = r.pincode
            WHERE p.district = :district
              AND r.created_at >= :since
            GROUP BY 1
            ORDER BY 1
        """),
        {"district": district, "since": since},
    )
    rows = result.fetchall()

    history_rows = [
        DailyUptimeRow(
            day=str(r.day),
            available_reports=r.available_reports,
            outage_reports=r.outage_reports,
            uptime_pct=_uptime_pct(r.available_reports, r.outage_reports),
        )
        for r in rows
    ]

    return ok(HistoryOut(scope=district, days=days, rows=history_rows).model_dump())
