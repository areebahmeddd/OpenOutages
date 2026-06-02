import asyncio
import csv
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Load .env before reading env vars (must precede app module imports).
load_dotenv(Path(__file__).parent / ".env")

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
logger = logging.getLogger(__name__)

DATABASE_URL = os.environ["DATABASE_URL"]
DATA_DIR = Path(__file__).parent / "data"
PINCODE_CSV = DATA_DIR / "karnataka_pincodes.csv"

DISCOM_MAP = {
    # district -> DISCOM
    "Bengaluru Urban": "BESCOM",
    "Bengaluru Rural": "BESCOM",
    "Chikkaballapura": "BESCOM",
    "Kolar": "BESCOM",
    "Ramanagara": "BESCOM",
    "Tumakuru": "BESCOM",
    "Dakshina Kannada": "MESCOM",
    "Udupi": "MESCOM",
    "Shivamogga": "MESCOM",
    "Chikkamagaluru": "MESCOM",
    "Hassan": "MESCOM",
    "Kodagu": "MESCOM",
    "Kalaburagi": "GESCOM",
    "Bidar": "GESCOM",
    "Yadgir": "GESCOM",
    "Raichur": "GESCOM",
    "Koppal": "GESCOM",
    "Ballari": "GESCOM",
    "Vijayapura": "HESCOM",
    "Bagalkote": "HESCOM",
    "Belagavi": "HESCOM",
    "Dharwad": "HESCOM",
    "Gadag": "HESCOM",
    "Haveri": "HESCOM",
    "Uttara Kannada": "HESCOM",
    "Mysuru": "CESC",
    "Chamarajanagar": "CESC",
    "Mandya": "CESC",
    "Davanagere": "HESCOM",
    "Chitradurga": "HESCOM",
}


async def fetch_pincode_csv() -> list[dict]:
    """Load Karnataka pincode CSV from the bundled data file."""
    if not PINCODE_CSV.exists():
        raise FileNotFoundError(
            f"Bundled CSV not found at {PINCODE_CSV}. "
            "It should be committed with the repo. "
            "If you deleted it, restore it from git."
        )
    logger.info("Loading bundled CSV: %s", PINCODE_CSV)
    with open(PINCODE_CSV, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def normalise_row(row: dict) -> dict | None:
    """
    Map a CSV row to the pincodes schema.
    Handles column name variants seen across different data.gov.in snapshots.
    """

    # Try multiple column name variants from different CSV snapshots.
    def get(*keys: str) -> str:
        for k in keys:
            v = row.get(k, "").strip()
            if v:
                return v
        return ""

    pincode = get("Pincode", "pincode", "PIN", "PIN Code")
    area = get("OfficeName", "office_name", "Area", "Post Office Name")
    district = get("District", "district", "Districtname")
    state = get("StateName", "state", "State")
    lat_s = get("Latitude", "lat")
    lon_s = get("Longitude", "lon")

    # Skip non-Karnataka rows in case the CSV contains extras.
    if "KARNATAKA" not in state.upper() and "Karnataka" not in state:
        return None

    if len(pincode) != 6 or not pincode.isdigit():
        return None

    try:
        lat = float(lat_s) if lat_s else None
        lon = float(lon_s) if lon_s else None
    except ValueError:
        lat = lon = None

    district = district.title()
    area = area.title()

    return {
        "pincode": pincode,
        "area_name": area or f"Area {pincode}",
        "district": district,
        "state": "Karnataka",
        "discom": DISCOM_MAP.get(district),
        "lat": lat,
        "lon": lon,
    }


async def run_seed() -> None:
    engine = create_async_engine(DATABASE_URL, echo=False)
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    # Import models so metadata is populated before create_all.
    # Using SQLAlchemy ORM here to avoid asyncpg's restriction on multi-statement SQL.
    import app.models  # noqa: F401
    from app.database import Base

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Schema applied.")

    raw_rows = await fetch_pincode_csv()
    logger.info("Raw CSV rows: %d", len(raw_rows))

    rows = [r for raw in raw_rows if (r := normalise_row(raw)) is not None]
    # Deduplicate by pincode (keep first).
    seen: set[str] = set()
    unique_rows: list[dict] = []
    for r in rows:
        if r["pincode"] not in seen:
            seen.add(r["pincode"])
            unique_rows.append(r)

    logger.info("Valid Karnataka pincodes: %d", len(unique_rows))

    async with Session() as db:
        if unique_rows:
            await db.execute(
                text("""
                    INSERT INTO pincodes (pincode, area_name, district, state, discom, lat, lon)
                    VALUES (:pincode, :area_name, :district, :state, :discom, :lat, :lon)
                    ON CONFLICT (pincode) DO NOTHING
                """),
                unique_rows,
            )
            logger.info("Pincodes inserted.")

        await db.execute(
            text("""
            INSERT INTO pincode_status (pincode, status, outage_count_30m, available_count_30m, updated_at)
            SELECT pincode, 'NO_DATA', 0, 0, NOW()
            FROM pincodes
            ON CONFLICT (pincode) DO NOTHING
        """)
        )
        logger.info("pincode_status seeded.")

        await db.execute(
            text("""
            INSERT INTO district_health (district, state, total_pincodes, no_data_count, health_pct, updated_at)
            SELECT district, state, COUNT(*), COUNT(*), 100.0, NOW()
            FROM pincodes
            GROUP BY district, state
            ON CONFLICT (district) DO NOTHING
        """)
        )
        logger.info("district_health seeded.")

        await db.commit()

    await engine.dispose()
    logger.info("Seed complete. Karnataka is ready.")


if __name__ == "__main__":
    asyncio.run(run_seed())
