import uuid
from datetime import UTC, datetime

from pydantic import BaseModel, Field

# Shared


def ok(data: object, updated_at: datetime | None = None) -> dict:
    """Wrap a payload in the standard success envelope."""
    return {"data": data, "meta": {"updated_at": updated_at or datetime.now(UTC)}}


# Report


class ReportCreate(BaseModel):
    pincode: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")
    type: str = Field(..., pattern=r"^(OUTAGE|AVAILABLE)$")
    reason: str | None = Field(None, pattern=r"^(weather|maintenance|unknown)$")


class ReportAccepted(BaseModel):
    id: uuid.UUID
    status: str = "accepted"
    cooldown_seconds: int


# Pincode status


class RecentReport(BaseModel):
    type: str
    reason: str | None
    created_at: datetime


class PincodeStatusOut(BaseModel):
    pincode: str
    area_name: str
    district: str
    discom: str | None
    status: str
    outage_count_30m: int
    available_count_30m: int
    last_report_at: datetime | None
    recent_reports: list[RecentReport]
    updated_at: datetime


# District


class DistrictOut(BaseModel):
    district: str
    state: str
    health_pct: float
    status: str  # OPERATIONAL | PARTIAL_OUTAGE | MAJOR_OUTAGE | NO_DATA
    total_pincodes: int
    available_count: int
    outage_count: int
    possible_count: int
    no_data_count: int
    updated_at: datetime


class DistrictDetailOut(DistrictOut):
    outage_pincodes: list[dict]  # [{pincode, area_name, outage_count_30m}]


# History


class DailyUptimeRow(BaseModel):
    day: str  # ISO date, e.g. "2026-05-30"
    available_reports: int
    outage_reports: int
    uptime_pct: float


class HistoryOut(BaseModel):
    scope: str  # pincode string or district name
    days: int
    rows: list[DailyUptimeRow]


# Planned outages


class PlannedOutageOut(BaseModel):
    id: uuid.UUID
    discom: str
    district: str | None
    affected_areas: list[str]
    pincodes: list[str]
    start_time: datetime | None
    end_time: datetime | None
    reason: str | None
    source_url: str | None
