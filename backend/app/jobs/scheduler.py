import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.config import settings
from app.jobs.aggregator import refresh_pincode_status
from app.jobs.scraper import run_scrapers

logger = logging.getLogger(__name__)

_scheduler: AsyncIOScheduler | None = None


def get_scheduler() -> AsyncIOScheduler:
    global _scheduler
    if _scheduler is None:
        _scheduler = AsyncIOScheduler(timezone="Asia/Kolkata")
    return _scheduler


def setup_jobs() -> AsyncIOScheduler:
    scheduler = get_scheduler()

    scheduler.add_job(
        refresh_pincode_status,
        trigger="interval",
        seconds=settings.AGGREGATOR_INTERVAL_SECONDS,
        id="aggregator",
        replace_existing=True,
        max_instances=1,
    )

    scheduler.add_job(
        run_scrapers,
        trigger="interval",
        seconds=settings.SCRAPER_INTERVAL_SECONDS,
        id="scraper",
        replace_existing=True,
        max_instances=1,
    )

    logger.info(
        "Jobs scheduled: aggregator every %ds, scraper every %ds",
        settings.AGGREGATOR_INTERVAL_SECONDS,
        settings.SCRAPER_INTERVAL_SECONDS,
    )
    return scheduler
