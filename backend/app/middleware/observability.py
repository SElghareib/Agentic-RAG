"""Observability middleware for request tracing and structured request logging

Works together with the OpenTelemetry instrumentation: FastAPIInstrumentor (added in
app.main) creates the server span, and this middleware tags it, measures latency and
returns the trace ID in the X-Trace-ID response header.
"""

import logging
import time
import uuid

from fastapi import Request, Response
from opentelemetry import trace
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

logger = logging.getLogger(__name__)


def _current_trace_id() -> str:
    """Use the active OpenTelemetry trace ID (searchable in Jaeger), else a random one."""
    ctx = trace.get_current_span().get_span_context()
    if ctx.is_valid:
        return format(ctx.trace_id, "032x")
    return uuid.uuid4().hex


class ObservabilityMiddleware(BaseHTTPMiddleware):
    """
    Middleware for request tracing, latency measurement, and structured logging.

    - Attaches trace_id / start_time to request.state
    - Measures total latency
    - Injects the trace ID into response headers
    - Logs structured request/response data
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        trace_id = _current_trace_id()
        start_time = time.perf_counter()

        request.state.trace_id = trace_id
        request.state.start_time = start_time

        span = trace.get_current_span()
        span.set_attribute("app.trace_id", trace_id)

        logger.info(
            "Request started",
            extra={
                "trace_id": trace_id,
                "method": request.method,
                "path": request.url.path,
                "client_ip": request.client.host if request.client else "unknown",
            },
        )

        try:
            response = await call_next(request)
        except Exception as exc:
            latency_ms = (time.perf_counter() - start_time) * 1000
            logger.error(
                "Request failed",
                extra={
                    "trace_id": trace_id,
                    "method": request.method,
                    "path": request.url.path,
                    "latency_ms": round(latency_ms, 2),
                    "error": str(exc),
                },
                exc_info=True,
            )
            span.record_exception(exc)
            span.set_attribute("error", True)
            raise

        latency_ms = (time.perf_counter() - start_time) * 1000
        response.headers["X-Trace-ID"] = trace_id

        logger.info(
            "Request completed",
            extra={
                "trace_id": trace_id,
                "status_code": response.status_code,
                "latency_ms": round(latency_ms, 2),
            },
        )
        span.set_attribute("latency.ms", latency_ms)

        return response


def get_trace_id_from_request(request: Request) -> str:
    """Extract trace ID from request"""
    return getattr(request.state, "trace_id", uuid.uuid4().hex)


def log_with_trace(
    logger_obj: logging.Logger, level: int, message: str, request: Request | None = None, **kwargs
):
    """Log a message with trace ID context"""
    if request:
        trace_id = getattr(request.state, "trace_id", "unknown")
    else:
        trace_id = "no-context"

    extra = kwargs.get("extra", {})
    extra["trace_id"] = trace_id
    kwargs["extra"] = extra

    logger_obj.log(level, f"[{trace_id}] {message}", **kwargs)
