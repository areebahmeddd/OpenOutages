import asyncio
import json

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from app.deps import get_redis

router = APIRouter(tags=["stream"])

KEEPALIVE_INTERVAL = 25  # seconds


@router.get("/stream")
async def stream_reports(
    district: str | None = Query(
        default=None,
        description="Filter to a specific district. Omit for statewide feed.",
    ),
    redis: aioredis.Redis = Depends(get_redis),
) -> StreamingResponse:
    """
    SSE endpoint. Each event is a JSON object on the `data:` field.

    Event types: `connected`, `report`, `keepalive`.
    """
    channel = f"reports:{district}" if district else "reports:all"

    async def generator():
        # Each SSE connection gets its own pubsub handle.
        pubsub = redis.pubsub()
        await pubsub.subscribe(channel)
        try:
            yield f"data: {json.dumps({'event': 'connected', 'channel': channel})}\n\n"

            last_keepalive = asyncio.get_event_loop().time()

            async for message in pubsub.listen():
                if message["type"] == "message":
                    yield f"data: {message['data']}\n\n"

                # Keepalive comment every KEEPALIVE_INTERVAL seconds.
                now = asyncio.get_event_loop().time()
                if now - last_keepalive >= KEEPALIVE_INTERVAL:
                    yield ": keepalive\n\n"
                    last_keepalive = now

        except asyncio.CancelledError:
            pass
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.aclose()

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # disable nginx buffering
            "Connection": "keep-alive",
        },
    )
