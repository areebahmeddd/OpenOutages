import asyncio
from pathlib import Path

import asyncpg

from app.config import settings


async def main() -> None:
    url = settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://").replace(
        "?ssl=require", ""
    )
    conn = await asyncpg.connect(url, ssl="require")
    sql = Path("migrations/001_initial.sql").read_text()
    await conn.execute(sql)
    print("Migrations applied OK")

    rows = await conn.fetch(
        "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename"
    )
    for r in rows:
        print(" -", r["tablename"])
    await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
