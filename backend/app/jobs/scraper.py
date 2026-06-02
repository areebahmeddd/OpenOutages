"""
Planned outage scrapers for GESCOM and MESCOM.

Scrapes each DISCOM's published PDF schedule pages, extracts outage
entries via regex, and upserts them by (discom, source_url, start_time).
"""

import logging
import re
import uuid
from datetime import datetime, timedelta, timezone
from io import BytesIO
from urllib.parse import urljoin

import httpx
import pdfplumber
from bs4 import BeautifulSoup
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import SessionLocal

logger = logging.getLogger(__name__)

GESCOM_INDEX = "https://gescom.karnataka.gov.in/17/proposed-outage-schedule/en"
MESCOM_INDEX = "https://mescom.karnataka.gov.in/45/proposed-outage-schedule/en"

HEADERS = {"User-Agent": ("Mozilla/5.0 (compatible; OpenOutages/1.0; +https://openoutages.in/bot)")}

# Matches lines like: "01-06-2026  09:00  to  17:00  Maintenance work"
_DATE_RE = re.compile(
    r"(\d{2}-\d{2}-\d{4})\s+(\d{2}:\d{2})\s+to\s+(\d{2}:\d{2})",
    re.IGNORECASE,
)

# Month names for link filtering
_MONTH_NAMES = [
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
]


def _parse_datetime(date_str: str, time_str: str) -> datetime | None:
    # Parse IST datetime (UTC+5:30) from separate date and time strings.
    try:
        dt = datetime.strptime(f"{date_str} {time_str}", "%d-%m-%Y %H:%M")
        ist_offset = timezone(timedelta(hours=5, minutes=30))
        return dt.replace(tzinfo=ist_offset)
    except ValueError:
        return None


async def _fetch_pdf_links(index_url: str, client: httpx.AsyncClient) -> list[tuple[str, str]]:
    """Return (pdf_url, district_hint) pairs for the current and next month."""
    now = datetime.now()
    current_month = now.strftime("%B").lower()
    next_month_num = now.month % 12 + 1
    next_month = _MONTH_NAMES[next_month_num - 1]

    try:
        resp = await client.get(index_url, timeout=20)
        resp.raise_for_status()
    except Exception as exc:
        logger.warning("Could not fetch index %s: %s", index_url, exc)
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    links: list[tuple[str, str]] = []

    for a in soup.find_all("a", href=True):
        href: str = a["href"]
        label = a.get_text(strip=True)
        href_lower = href.lower()
        label_lower = label.lower()

        if not href.endswith(".pdf"):
            continue

        # Keep only current/next month PDFs.
        if current_month in href_lower or current_month in label_lower:
            links.append((urljoin(index_url, href), label))
        elif next_month in href_lower or next_month in label_lower:
            links.append((urljoin(index_url, href), label))

    return links


def _extract_outage_records(
    pdf_bytes: bytes, discom: str, district_hint: str, source_url: str
) -> list[dict]:
    """Extract structured outage records from a PDF. Returns dicts for bulk insert."""
    records: list[dict] = []
    try:
        with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
            full_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    except Exception as exc:
        logger.warning("pdfplumber failed on %s: %s", source_url, exc)
        return records

    # Scan lines for the date/time pattern.
    lines = full_text.splitlines()
    for i, line in enumerate(lines):
        m = _DATE_RE.search(line)
        if not m:
            continue

        date_str, start_time, end_time = m.group(1), m.group(2), m.group(3)
        start_dt = _parse_datetime(date_str, start_time)
        end_dt = _parse_datetime(date_str, end_time)

        # Include surrounding lines as context for affected area description.
        context_lines = []
        if i > 0:
            context_lines.append(lines[i - 1].strip())
        context_lines.append(line.strip())
        if i < len(lines) - 1:
            context_lines.append(lines[i + 1].strip())
        raw_text = " | ".join(filter(None, context_lines))

        records.append(
            {
                "id": uuid.uuid4(),
                "discom": discom,
                "district": district_hint or None,
                "affected_areas": [district_hint] if district_hint else [],
                "pincodes": [],  # pincode resolution deferred to phase 2
                "start_time": start_dt,
                "end_time": end_dt,
                "reason": "maintenance",
                "source_url": source_url,
                "raw_text": raw_text,
            }
        )

    return records


async def _upsert_records(records: list[dict], db: AsyncSession) -> None:
    if not records:
        return
    # Dedup by (discom, source_url, start_time) via the named unique constraint.
    await db.execute(
        text("""
            INSERT INTO planned_outages
                (id, discom, district, affected_areas, pincodes,
                 start_time, end_time, reason, source_url, raw_text)
            VALUES
                (:id, :discom, :district, :affected_areas, :pincodes,
                 :start_time, :end_time, :reason, :source_url, :raw_text)
            ON CONFLICT ON CONSTRAINT uq_planned_discom_url_start DO NOTHING
        """),
        [
            {
                **r,
                "id": str(r["id"]),
                "affected_areas": r["affected_areas"],
                "pincodes": r["pincodes"],
                "start_time": r["start_time"],
                "end_time": r["end_time"],
            }
            for r in records
        ],
    )
    await db.commit()


async def _scrape_board(discom: str, index_url: str) -> int:
    """Scrape a single DISCOM index page. Returns number of records upserted."""
    total = 0
    async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True) as client:
        pdf_links = await _fetch_pdf_links(index_url, client)
        logger.info("%s: found %d PDFs for current/next month", discom, len(pdf_links))

        async with SessionLocal() as db:
            for pdf_url, label in pdf_links:
                try:
                    pdf_resp = await client.get(pdf_url, timeout=30)
                    pdf_resp.raise_for_status()
                except Exception as exc:
                    logger.warning("%s: failed to fetch PDF %s: %s", discom, pdf_url, exc)
                    continue

                records = _extract_outage_records(pdf_resp.content, discom, label, pdf_url)
                if records:
                    await _upsert_records(records, db)
                    total += len(records)
                    logger.info("%s: upserted %d records from %s", discom, len(records), pdf_url)

    return total


async def run_scrapers() -> None:
    """Entry point called by APScheduler."""
    scrapers = [
        ("GESCOM", GESCOM_INDEX),
        ("MESCOM", MESCOM_INDEX),
    ]
    for discom, url in scrapers:
        try:
            count = await _scrape_board(discom, url)
            logger.info("Scraper %s done: %d records upserted.", discom, count)
        except Exception as exc:
            logger.error("Scraper %s failed: %s", discom, exc, exc_info=True)
