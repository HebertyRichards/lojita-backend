import asyncio

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class FIFOQueueMiddleware(BaseHTTPMiddleware):
    """
    Bounded FIFO queue for incoming requests.

    - max_concurrent: slots being actively processed (semaphore slots).
    - max_queued: how many requests can wait before the server returns 503.

    When the queue is full the server rejects early instead of accumulating
    work indefinitely, which would exhaust memory and eventually the event loop.
    """

    def __init__(
        self,
        app,
        max_concurrent: int = 10,
        max_queued: int = 100,
    ) -> None:
        super().__init__(app)
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._max_queued = max_queued
        self._waiting = 0

    async def dispatch(self, request: Request, call_next) -> Response:
        if self._waiting >= self._max_queued:
            return JSONResponse(
                {"detail": "Too many requests — server queue is full"},
                status_code=503,
            )

        self._waiting += 1
        acquired = False
        try:
            await self._semaphore.acquire()
            acquired = True
            self._waiting -= 1
            return await call_next(request)
        finally:
            if acquired:
                self._semaphore.release()
            else:
                self._waiting -= 1
