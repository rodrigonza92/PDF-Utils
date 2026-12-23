"""Global concurrency and rate limits for heavy conversions.

Heavy operations (LibreOffice, OCRmyPDF, Ghostscript, etc.) can consume CPU and
memory for minutes. A single process-wide semaphore caps how many run at once
and returns a clear 503 when the service is busy; a dedicated RateLimiter gives
these endpoints a stricter per-client quota than ordinary operations.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

from fastapi import HTTPException, Request, status

from app.config.settings import settings
from app.core.rate_limit import RateLimiter
from app.middleware.rate_limit import RateLimitExceeded

logger = logging.getLogger(__name__)


class HeavyConversionLimiter:
    """Bounded async semaphore for heavy conversions in this process."""

    def __init__(self, max_concurrency: int):
        self.max_concurrency = max(1, int(max_concurrency))
        self._semaphore = asyncio.Semaphore(self.max_concurrency)
        self.active = 0

    async def try_acquire(self) -> bool:
        """Acquire a slot without waiting; return False when all are taken."""
        if self._semaphore.locked():
            return False
        acquired = await self._semaphore.acquire()
        if acquired:
            self.active += 1
        return bool(acquired)

    def release(self) -> None:
        """Release a previously acquired slot."""
        if self.active > 0:
            self.active -= 1
        self._semaphore.release()


_heavy_conversion_limiter: Optional[HeavyConversionLimiter] = None
_heavy_rate_limiter: Optional[RateLimiter] = None
_heavy_rate_config: Optional[tuple[int, int, int]] = None


def get_heavy_conversion_limiter() -> HeavyConversionLimiter:
    """Return the process-wide heavy conversion limiter."""
    global _heavy_conversion_limiter
    configured = settings.heavy_conversion_max_concurrency
    if (
        _heavy_conversion_limiter is None
        or _heavy_conversion_limiter.max_concurrency != configured
    ):
        if _heavy_conversion_limiter is not None and _heavy_conversion_limiter.active > 0:
            # Never discard a semaphore with slots currently held.
            return _heavy_conversion_limiter
        _heavy_conversion_limiter = HeavyConversionLimiter(configured)
    return _heavy_conversion_limiter


def reset_heavy_conversion_limiter() -> None:
    """Drop the limiter instance (used by tests after changing settings)."""
    global _heavy_conversion_limiter
    _heavy_conversion_limiter = None


def get_heavy_rate_limiter() -> RateLimiter:
    """Return the dedicated RateLimiter for heavy conversion endpoints."""
    global _heavy_rate_limiter, _heavy_rate_config
    config = (
        settings.heavy_rate_limit_requests,
        settings.heavy_rate_limit_period,
        settings.rate_limit_burst,
    )
    if _heavy_rate_limiter is None or _heavy_rate_config != config:
        _heavy_rate_limiter = RateLimiter(
            requests=config[0],
            period=config[1],
            burst=config[2],
        )
        _heavy_rate_config = config
    return _heavy_rate_limiter


def reset_heavy_rate_limiter() -> None:
    """Drop the heavy rate limiter instance (used by tests)."""
    global _heavy_rate_limiter, _heavy_rate_config
    _heavy_rate_limiter = None
    _heavy_rate_config = None


async def enforce_heavy_conversion_limits(request: Request) -> None:
    """FastAPI dependency applying the heavy rate limit and concurrency slot."""
    if settings.enable_rate_limiting:
        client_ip = _client_ip(request)
        limiter = get_heavy_rate_limiter()
        info = limiter.check_rate_limit(
            client_ip=client_ip,
            endpoint=request.url.path,
        )
        if not info.allowed:
            raise RateLimitExceeded(
                retry_after=info.retry_after or 1,
                limit=info.limit,
                period=info.period,
                detail=(
                    "Rate limit exceeded for heavy conversions: "
                    f"{info.limit} requests per {info.period} seconds"
                ),
            )

    slot = get_heavy_conversion_limiter()
    acquired = await slot.try_acquire()
    if not acquired:
        logger.warning(
            "Heavy conversion rejected: all %s slots are busy",
            slot.max_concurrency,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The server is busy with other conversions; please try again shortly.",
            headers={"Retry-After": "5"},
        )
    try:
        yield
    finally:
        slot.release()


def _client_ip(request: Request) -> str:
    """Resolve the client address the same way the global middleware does."""
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip
    if request.client:
        return request.client.host
    return "unknown"
