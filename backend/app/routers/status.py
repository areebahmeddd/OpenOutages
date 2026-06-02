from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db
from app.models import DistrictHealth, Pincode, PincodeStatus, Report
from app.schemas import (
    DistrictDetailOut,
    DistrictOut,
    PincodeStatusOut,
    RecentReport,
    ok,
)

router = APIRouter(tags=["status"])


def _district_label(health_pct: float, outage_count: int, total: int) -> str:
    if total == 0:
        return "NO_DATA"
    if outage_count == 0:
        return "OPERATIONAL"
    pct = outage_count / total * 100
    if pct < 5:
        return "OPERATIONAL"
    if pct < 20:
        return "PARTIAL_OUTAGE"
    return "MAJOR_OUTAGE"


@router.get("/status/pincode/{pincode}")
async def get_pincode_status(pincode: str, db: AsyncSession = Depends(get_db)) -> dict:
    # Validate format before hitting the DB (malformed input -> 422, not 404).
    if not (len(pincode) == 6 and pincode.isdigit()):
        raise HTTPException(
            status_code=422,
            detail={
                "error": "INVALID_PINCODE",
                "message": "Pincode must be exactly 6 digits",
            },
        )

    pc = await db.get(Pincode, pincode)
    if pc is None:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "PINCODE_NOT_FOUND",
                "message": f"Pincode {pincode} not found",
            },
        )

    ps = await db.get(PincodeStatus, pincode)
    if ps is None:
        # Aggregator hasn't run yet for this pincode; return safe defaults.
        ps = PincodeStatus(
            pincode=pincode,
            status="NO_DATA",
            outage_count_30m=0,
            available_count_30m=0,
        )

    # Last 5 reports for this pincode.
    result = await db.execute(
        select(Report).where(Report.pincode == pincode).order_by(Report.created_at.desc()).limit(5)
    )
    recent = result.scalars().all()

    data = PincodeStatusOut(
        pincode=pc.pincode,
        area_name=pc.area_name,
        district=pc.district,
        discom=pc.discom,
        status=ps.status,
        outage_count_30m=ps.outage_count_30m,
        available_count_30m=ps.available_count_30m,
        last_report_at=ps.last_report_at,
        recent_reports=[
            RecentReport(type=r.type, reason=r.reason, created_at=r.created_at) for r in recent
        ],
        updated_at=ps.updated_at if ps.updated_at else datetime.now(UTC),
    )

    return ok(data.model_dump(), updated_at=data.updated_at)


@router.get("/districts")
async def list_districts(db: AsyncSession = Depends(get_db)) -> dict:
    result = await db.execute(select(DistrictHealth).order_by(DistrictHealth.district))
    rows = result.scalars().all()

    districts = [
        DistrictOut(
            district=r.district,
            state=r.state,
            health_pct=float(r.health_pct),
            status=_district_label(float(r.health_pct), r.outage_count, r.total_pincodes),
            total_pincodes=r.total_pincodes,
            available_count=r.available_count,
            outage_count=r.outage_count,
            possible_count=r.possible_count,
            no_data_count=r.no_data_count,
            updated_at=r.updated_at,
        ).model_dump()
        for r in rows
    ]

    return ok(districts, updated_at=datetime.now(UTC))


@router.get("/status/district/{district}")
async def get_district_status(district: str, db: AsyncSession = Depends(get_db)) -> dict:
    dh = await db.get(DistrictHealth, district)
    if dh is None:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "DISTRICT_NOT_FOUND",
                "message": f"District '{district}' not found",
            },
        )

    # Pincodes with active or possible outages.
    result = await db.execute(
        select(PincodeStatus, Pincode)
        .join(Pincode, Pincode.pincode == PincodeStatus.pincode)
        .where(
            Pincode.district == district,
            PincodeStatus.status.in_(["OUTAGE", "POSSIBLE_OUTAGE"]),
        )
        .order_by(PincodeStatus.outage_count_30m.desc())
    )
    outage_rows = [
        {
            "pincode": ps.pincode,
            "area_name": pc.area_name,
            "status": ps.status,
            "outage_count_30m": ps.outage_count_30m,
        }
        for ps, pc in result.all()
    ]

    data = DistrictDetailOut(
        district=dh.district,
        state=dh.state,
        health_pct=float(dh.health_pct),
        status=_district_label(float(dh.health_pct), dh.outage_count, dh.total_pincodes),
        total_pincodes=dh.total_pincodes,
        available_count=dh.available_count,
        outage_count=dh.outage_count,
        possible_count=dh.possible_count,
        no_data_count=dh.no_data_count,
        updated_at=dh.updated_at,
        outage_pincodes=outage_rows,
    )

    return ok(data.model_dump(), updated_at=data.updated_at)
