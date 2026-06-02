import logging

from sqlalchemy import text

from app.config import settings
from app.database import SessionLocal

logger = logging.getLogger(__name__)


async def refresh_pincode_status() -> None:
    """
    Recompute pincode_status from raw reports in the last 30 minutes.

    Status thresholds (applied in priority order):
      OUTAGE          - 4+ outage reports from 3+ distinct reporter hashes
      POSSIBLE_OUTAGE - 2+ outage reports
      AVAILABLE       - at least 1 available report, 0 outage reports
      NO_DATA         - no reports in window
    """
    async with SessionLocal() as db:
        params = {
            "outage_threshold": settings.OUTAGE_REPORT_THRESHOLD,
            "reporter_threshold": settings.OUTAGE_REPORTER_THRESHOLD,
            "possible_threshold": settings.POSSIBLE_OUTAGE_THRESHOLD,
            "window_minutes": settings.REPORT_WINDOW_MINUTES,
        }

        await db.execute(
            text("""
            INSERT INTO pincode_status
                (pincode, status, outage_count_30m, available_count_30m, last_report_at, updated_at)
            SELECT
                p.pincode,
                CASE
                    WHEN COALESCE(r.outage_count, 0) >= :outage_threshold
                     AND COALESCE(r.unique_reporters, 0) >= :reporter_threshold THEN 'OUTAGE'
                    WHEN COALESCE(r.outage_count, 0) >= :possible_threshold     THEN 'POSSIBLE_OUTAGE'
                    WHEN COALESCE(r.available_count, 0) >= 1                    THEN 'AVAILABLE'
                    ELSE 'NO_DATA'
                END AS status,
                COALESCE(r.outage_count,    0) AS outage_count_30m,
                COALESCE(r.available_count, 0) AS available_count_30m,
                r.last_at,
                NOW()
            FROM pincodes p
            LEFT JOIN (
                SELECT
                    pincode,
                    COUNT(*)                          FILTER (WHERE type = 'OUTAGE')    AS outage_count,
                    COUNT(*)                          FILTER (WHERE type = 'AVAILABLE') AS available_count,
                    COUNT(DISTINCT reporter_hash)     FILTER (WHERE type = 'OUTAGE')    AS unique_reporters,
                    MAX(created_at)                                                      AS last_at
                FROM reports
                WHERE created_at > NOW() - INTERVAL '1 minute' * :window_minutes
                GROUP BY pincode
            ) r ON p.pincode = r.pincode
            ON CONFLICT (pincode) DO UPDATE SET
                status               = EXCLUDED.status,
                outage_count_30m     = EXCLUDED.outage_count_30m,
                available_count_30m  = EXCLUDED.available_count_30m,
                last_report_at       = EXCLUDED.last_report_at,
                updated_at           = EXCLUDED.updated_at
        """),
            params,
        )

        await db.execute(
            text("""
            INSERT INTO district_health
                (district, state, total_pincodes, available_count, outage_count,
                 possible_count, no_data_count, health_pct, updated_at)
            SELECT
                p.district,
                p.state,
                COUNT(*)                                                        AS total_pincodes,
                COUNT(*) FILTER (WHERE ps.status = 'AVAILABLE')                 AS available_count,
                COUNT(*) FILTER (WHERE ps.status = 'OUTAGE')                    AS outage_count,
                COUNT(*) FILTER (WHERE ps.status = 'POSSIBLE_OUTAGE')           AS possible_count,
                COUNT(*) FILTER (WHERE ps.status = 'NO_DATA')                   AS no_data_count,
                ROUND(
                    100.0
                    * COUNT(*) FILTER (WHERE ps.status NOT IN ('OUTAGE','POSSIBLE_OUTAGE'))
                    / NULLIF(COUNT(*), 0),
                    2
                )                                                               AS health_pct,
                NOW()
            FROM pincodes p
            JOIN pincode_status ps ON ps.pincode = p.pincode
            GROUP BY p.district, p.state
            ON CONFLICT (district) DO UPDATE SET
                total_pincodes  = EXCLUDED.total_pincodes,
                available_count = EXCLUDED.available_count,
                outage_count    = EXCLUDED.outage_count,
                possible_count  = EXCLUDED.possible_count,
                no_data_count   = EXCLUDED.no_data_count,
                health_pct      = EXCLUDED.health_pct,
                updated_at      = EXCLUDED.updated_at
        """)
        )

        await db.commit()
        logger.info("Aggregator: pincode_status + district_health refreshed.")
