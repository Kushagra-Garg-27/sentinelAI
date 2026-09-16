"""
Request logging and correlation middleware.

Assigns a unique X-Request-ID to every incoming request and logs request duration.
"""

import logging
import time
import uuid
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("sentinel.access")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware that:
    1. Extracts or generates a unique correlation ID (X-Request-ID).
    2. Measures response latency in milliseconds.
    3. Adds X-Request-ID and X-Response-Time headers to the response.
    4. Emits structured log entry for every HTTP request.
    """

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id

        start_time = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception as exc:
            duration_ms = (time.perf_counter() - start_time) * 1000.0
            logger.error(
                "[%s] %s %s ERROR after %.2fms: %s",
                request_id,
                request.method,
                request.url.path,
                duration_ms,
                exc,
            )
            raise exc

        duration_ms = (time.perf_counter() - start_time) * 1000.0
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time"] = f"{duration_ms:.2f}ms"

        # Suppress routine health check log spam if needed, or log at debug level
        if request.url.path in ("/health", "/health/"):
            logger.debug(
                "[%s] %s %s %d (%.2fms)",
                request_id,
                request.method,
                request.url.path,
                response.status_code,
                duration_ms,
            )
        else:
            logger.info(
                "[%s] %s %s %d (%.2fms)",
                request_id,
                request.method,
                request.url.path,
                response.status_code,
                duration_ms,
            )

        return response
