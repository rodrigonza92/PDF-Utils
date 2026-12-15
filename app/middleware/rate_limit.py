"""Rate limiting middleware for FastAPI.

This middleware provides rate limiting for API endpoints to prevent abuse
and ensure fair usage.
"""

import logging
from typing import Callable, Optional
from fastapi import Request, Response, HTTPException, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.core.rate_limit import RateLimiter, get_rate_limiter, RateLimitInfo
from app.config.settings import settings

logger = logging.getLogger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Middleware for rate limiting API requests."""
    
    def __init__(
        self,
        app: ASGIApp,
        rate_limiter: RateLimiter = None,
        exclude_paths: list = None,
        exclude_methods: list = None
    ):
        """Initialize rate limit middleware.
        
        Args:
            app: ASGI application
            rate_limiter: Rate limiter instance (uses global if not provided)
            exclude_paths: List of paths to exclude from rate limiting
            exclude_methods: List of HTTP methods to exclude
        """
        super().__init__(app)
        self.rate_limiter = rate_limiter or get_rate_limiter()
        
        # Default excluded paths (health checks, static files, etc.)
        self.exclude_paths = exclude_paths or [
            "/health",
            "/license-status",
            "/static",
            "/docs",
            "/openapi.json",
            "/redoc"
        ]
        
        # Default excluded methods
        self.exclude_methods = exclude_methods or ["OPTIONS", "HEAD"]
        
        logger.info(
            f"Rate limit middleware initialized. "
            f"Excluded paths: {self.exclude_paths}, "
            f"Excluded methods: {self.exclude_methods}"
        )
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request and apply rate limiting.
        
        Args:
            request: Incoming request
            call_next: Next middleware or route handler
            
        Returns:
            Response from the next handler
        """
        # Check if rate limiting is enabled
        if not settings.enable_rate_limiting:
            return await call_next(request)
        
        # Check if path should be excluded
        path = request.url.path
        if any(path.startswith(excluded) for excluded in self.exclude_paths):
            return await call_next(request)
        
        # Check if method should be excluded
        if request.method in self.exclude_methods:
            return await call_next(request)
        
        # Get client IP
        client_ip = self._get_client_ip(request)
        
        # Check rate limit
        rate_limit_info = self.rate_limiter.check_rate_limit(
            client_ip=client_ip,
            endpoint=path
        )
        
        # Add rate limit headers to response
        response = await call_next(request)
        
        # Add rate limit headers
        response.headers["X-RateLimit-Limit"] = str(rate_limit_info.limit)
        response.headers["X-RateLimit-Remaining"] = str(rate_limit_info.remaining)
        response.headers["X-RateLimit-Reset"] = str(int(rate_limit_info.reset_time.timestamp()))
        
        # If rate limit exceeded, return 429
        if not rate_limit_info.allowed:
            logger.warning(
                f"Rate limit exceeded for IP {client_ip} on {path}. "
                f"Retry after {rate_limit_info.retry_after}s"
            )
            
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "error": "Rate limit exceeded",
                    "message": "Too many requests. Please try again later.",
                    "retry_after": rate_limit_info.retry_after,
                    "limit": rate_limit_info.limit,
                    "period": rate_limit_info.period
                },
                headers={
                    "X-RateLimit-Limit": str(rate_limit_info.limit),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(int(rate_limit_info.reset_time.timestamp())),
                    "Retry-After": str(rate_limit_info.retry_after)
                }
            )
        
        return response
    
    def _get_client_ip(self, request: Request) -> str:
        """Get client IP address from request.
        
        Args:
            request: Incoming request
            
        Returns:
            Client IP address
        """
        # Check for forwarded headers (behind proxy)
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            # Get the first IP in the chain
            return forwarded_for.split(",")[0].strip()
        
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        
        # Fall back to direct connection
        if request.client:
            return request.client.host
        
        return "unknown"


class RateLimitExceeded(HTTPException):
    """Exception raised when rate limit is exceeded."""
    
    def __init__(
        self,
        retry_after: int,
        limit: int,
        period: int,
        detail: str = None
    ):
        """Initialize rate limit exceeded exception.
        
        Args:
            retry_after: Seconds to wait before retrying
            limit: Rate limit
            period: Rate limit period
            detail: Optional detail message
        """
        self.retry_after = retry_after
        self.limit = limit
        self.period = period
        
        if detail is None:
            detail = f"Rate limit exceeded: {limit} requests per {period} seconds"
        
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=detail
        )
        
        self.headers = {
            "Retry-After": str(retry_after),
            "X-RateLimit-Limit": str(limit),
            "X-RateLimit-Period": str(period)
        }


async def check_rate_limit_dependency(request: Request) -> None:
    """Dependency function to check rate limit in route handlers.
    
    This can be used as a dependency in FastAPI routes to apply
    rate limiting at the route level instead of globally.
    
    Args:
        request: Incoming request
        
    Raises:
        RateLimitExceeded: If rate limit is exceeded
    """
    if not settings.enable_rate_limiting:
        return
    
    rate_limiter = get_rate_limiter()
    client_ip = RateLimitMiddleware._get_client_ip(None, request)
    path = request.url.path
    
    rate_limit_info = rate_limiter.check_rate_limit(
        client_ip=client_ip,
        endpoint=path
    )
    
    if not rate_limit_info.allowed:
        raise RateLimitExceeded(
            retry_after=rate_limit_info.retry_after,
            limit=rate_limit_info.limit,
            period=rate_limit_info.period
        )
