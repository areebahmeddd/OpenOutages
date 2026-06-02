import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Double,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Pincode(Base):
    __tablename__ = "pincodes"

    pincode: Mapped[str] = mapped_column(String(6), primary_key=True)
    area_name: Mapped[str] = mapped_column(Text, nullable=False)
    district: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False, default="Karnataka")
    discom: Mapped[str | None] = mapped_column(Text)
    lat: Mapped[float | None] = mapped_column(Double)
    lon: Mapped[float | None] = mapped_column(Double)


class Report(Base):
    __tablename__ = "reports"

    __table_args__ = (
        CheckConstraint("type IN ('OUTAGE','AVAILABLE')", name="ck_report_type"),
        CheckConstraint(
            "reason IN ('weather','maintenance','unknown') OR reason IS NULL",
            name="ck_report_reason",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pincode: Mapped[str] = mapped_column(String(6), ForeignKey("pincodes.pincode"), nullable=False)
    type: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    reporter_hash: Mapped[str] = mapped_column(String(32), nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False, default="web")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )


class PincodeStatus(Base):
    __tablename__ = "pincode_status"

    pincode: Mapped[str] = mapped_column(
        String(6), ForeignKey("pincodes.pincode"), primary_key=True
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'NO_DATA'"))
    outage_count_30m: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    available_count_30m: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    last_report_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )


class DistrictHealth(Base):
    __tablename__ = "district_health"

    district: Mapped[str] = mapped_column(Text, primary_key=True)
    state: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'Karnataka'"))
    total_pincodes: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    available_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    outage_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    possible_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    no_data_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    health_pct: Mapped[float] = mapped_column(
        Numeric(5, 2), nullable=False, server_default=text("100.0")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )


class PlannedOutage(Base):
    __tablename__ = "planned_outages"

    __table_args__ = (
        UniqueConstraint(
            "discom",
            "source_url",
            "start_time",
            name="uq_planned_discom_url_start",
            postgresql_nulls_not_distinct=True,
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    discom: Mapped[str] = mapped_column(Text, nullable=False)
    district: Mapped[str | None] = mapped_column(Text)
    affected_areas: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    pincodes: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    start_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(Text)
    raw_text: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )
