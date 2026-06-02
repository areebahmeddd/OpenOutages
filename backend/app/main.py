import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import engine
from app.deps import get_redis_pool
from app.jobs.aggregator import refresh_pincode_status
from app.jobs.scheduler import setup_jobs
from app.routers import history, planned, reports, status, stream

# Attach to uvicorn's logger so our messages appear alongside its output.
logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    try:
        # Verify DB
        from sqlalchemy import text

        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        logger.info("Database connection OK.")

        # Verify Redis
        redis = get_redis_pool()
        await redis.ping()
        logger.info("Redis connection OK.")

        # Warm up status tables before the first request.
        await refresh_pincode_status()
        logger.info("Initial aggregator run complete.")

        # Start background scheduler
        scheduler = setup_jobs()
        scheduler.start()
        logger.info("Scheduler started.")
    except Exception as exc:
        logger.error("Startup failed: %s", exc, exc_info=True)
        raise

    yield

    # Shutdown
    try:
        scheduler.shutdown(wait=False)
    except Exception:
        pass
    await engine.dispose()
    try:
        await redis.aclose()
    except Exception:
        pass
    logger.info("OpenOutages backend shutdown complete.")


app = FastAPI(
    title="OpenOutages API",
    version="1.0.0",
    description="Crowdsourced, real-time electricity outage tracking across India.",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# All routes live under /api/v1.
PREFIX = "/api/v1"

app.include_router(reports.router, prefix=PREFIX)
app.include_router(status.router, prefix=PREFIX)
app.include_router(stream.router, prefix=PREFIX)
app.include_router(history.router, prefix=PREFIX)
app.include_router(planned.router, prefix=PREFIX)


@app.get("/api/health", tags=["meta"])
async def health() -> dict:
    return {"status": "ok", "state": settings.STATE}
