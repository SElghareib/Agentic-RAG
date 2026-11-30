"""Rate limiting middleware using SlowAPI"""

from slowapi import Limiter
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from app.core.config import settings


# Default limit applies to every route, keyed by client IP address.
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[f"{settings.RATE_LIMIT_PER_MINUTE}/minute"],
)


def setup_rate_limiter(app):
    """
    Configure rate limiting for the FastAPI application.

    Must be called while the app is being built (before startup): Starlette
    refuses to add middleware to an app that is already running.

    Limits are per client IP address. Behind a reverse proxy, configure uvicorn
    with --proxy-headers so the real client address is used.
    """
    app.state.limiter = limiter
    app.add_middleware(SlowAPIMiddleware)


def rate_limit_requests(per_minute: int = None):
    """
    Decorator for applying a stricter limit to a specific endpoint.

    Usage:
        @router.get("/endpoint")
        @rate_limit_requests(per_minute=10)
        async def endpoint(request: Request):
            ...
    """
    limit_value = per_minute or settings.RATE_LIMIT_PER_MINUTE

    def decorator(func):
        return limiter.limit(f"{limit_value}/minute")(func)

    return decorator
