"""Route-level guard utilities."""

import asyncio
from typing import Any, Coroutine, TypeVar

from fastapi import HTTPException
from starlette.requests import Request

T = TypeVar("T")

_DISCONNECT_POLL_INTERVAL = 0.05


async def run_with_disconnect_guard(request: Request, coro: Coroutine[Any, Any, T]) -> T:
    """Run *coro* as a task and cancel it if the HTTP client disconnects first.

    When the client disconnects the upstream task is cancelled and
    HTTPException(499) is raised so FastAPI can close the connection cleanly.
    If the upstream task finishes first its result is returned normally and any
    exception it raised is re-raised so callers can handle it as usual.
    """
    upstream_task = asyncio.create_task(coro)

    async def _watch_disconnect() -> bool:
        while True:
            if await request.is_disconnected():
                return True
            await asyncio.sleep(_DISCONNECT_POLL_INTERVAL)

    disconnect_task = asyncio.create_task(_watch_disconnect())

    done, pending = await asyncio.wait(
        {upstream_task, disconnect_task},
        return_when=asyncio.FIRST_COMPLETED,
    )

    for task in pending:
        task.cancel()
        try:
            await task
        except (asyncio.CancelledError, Exception):
            pass

    if upstream_task not in done:
        raise HTTPException(status_code=499, detail="Client closed request")

    return upstream_task.result()
