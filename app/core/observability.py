import json
import logging
import time
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

logger = logging.getLogger("shelfwatch")

HTTP_REQUESTS_TOTAL = Counter(
    "shelfwatch_http_requests_total",
    "Total number of HTTP requests",
    ["method", "path", "status"],
)
HTTP_ERRORS_TOTAL = Counter(
    "shelfwatch_http_errors_total",
    "Total number of HTTP error responses (4xx/5xx)",
    ["method", "path", "status"],
)
HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "shelfwatch_http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
)
STOCK_MOVEMENTS_TOTAL = Counter(
    "shelfwatch_stock_movements_total",
    "Total number of stock movements recorded",
    ["operation"],
)
ALERTS_TOTAL = Counter(
    "shelfwatch_alerts_total",
    "Total number of alerts triggered",
    ["alert_type"],
)


def configure_logging(level: int = logging.INFO) -> None:
    """Configure structured logging for the ShelfWatch application."""
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    logger.setLevel(level)


async def metrics_and_logging_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Record HTTP request metrics and emit structured JSON request logs."""
    start = time.perf_counter()
    response = await call_next(request)
    duration = time.perf_counter() - start

    path = request.url.path
    method = request.method
    status_str = str(response.status_code)

    HTTP_REQUESTS_TOTAL.labels(method=method, path=path, status=status_str).inc()
    HTTP_REQUEST_DURATION_SECONDS.labels(method=method, path=path).observe(duration)
    if response.status_code >= 400:
        HTTP_ERRORS_TOTAL.labels(method=method, path=path, status=status_str).inc()

    logger.info(
        json.dumps({
            "event": "http_request",
            "method": method,
            "path": path,
            "status": response.status_code,
            "duration_ms": round(duration * 1000, 2),
        })
    )
    return response


def metrics_endpoint() -> Response:
    """Expose Prometheus metrics in text exposition format."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
