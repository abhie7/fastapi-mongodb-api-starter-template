"""
Simplified memory-based rate limiting middleware.
"""
import time
from typing import Dict, Tuple
from collections import defaultdict, deque
from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware
import structlog

from ..config.settings import settings

logger = structlog.get_logger(__name__)


class MemoryRateLimiter:
    """Simple in-memory rate limiter using sliding window"""

    def __init__(self):
        self.requests: Dict[str, deque] = defaultdict(deque)

    async def is_allowed(self, key: str, limit: int, window: int = 60) -> Tuple[bool, Dict[str, int]]:
        """Check if request is allowed within rate limit"""
        current_time = time.time()
        window_start = current_time - window

        # Clean old requests outside the window
        while self.requests[key] and self.requests[key][0] <= window_start:
            self.requests[key].popleft()

        # Check if under limit
        current_count = len(self.requests[key])
        is_allowed = current_count < limit

        if is_allowed:
            self.requests[key].append(current_time)

        # Rate limit info
        remaining = max(0, limit - current_count - (1 if is_allowed else 0))
        reset_time = int(current_time + window)

        return is_allowed, {
            "limit": limit,
            "current": current_count,
            "remaining": remaining,
            "reset": reset_time,
            "retry_after": max(1, int(window - (current_time - (self.requests[key][0] if self.requests[key] else current_time))))
        }


# Global rate limiter instance
rate_limiter = MemoryRateLimiter()


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple rate limiting middleware"""

    # Paths that don't require rate limiting
    EXEMPT_PATHS = {"/health", "/docs", "/redoc", "/openapi.json"}

    async def dispatch(self, request: Request, call_next):
        """Apply rate limiting to requests"""
        # Skip rate limiting for exempt paths
        if request.url.path in self.EXEMPT_PATHS:
            return await call_next(request)

        try:
            # Get user data if available
            user_data = getattr(request.state, 'user', None)

            # Determine rate limiting key and limits
            if user_data:
                user_id = user_data.get('user_id')
                rate_limit_key = f"user:{user_id}"
                rate_limit = settings.API_RATE_LIMIT_PER_MINUTE
            else:
                # Use IP-based rate limiting for unauthenticated requests
                rate_limit_key = self._get_client_ip(request)
                rate_limit = settings.API_RATE_LIMIT_PER_MINUTE // 2

            # Check rate limit
            is_allowed, rate_info = await rate_limiter.is_allowed(
                key=rate_limit_key,
                limit=rate_limit,
                window=60  # 1 minute window
            )

            if not is_allowed:
                logger.warning(
                    "Rate limit exceeded",
                    request_id=getattr(request.state, 'request_id', 'unknown'),
                    rate_limit_key=rate_limit_key,
                    limit=rate_limit,
                    path=request.url.path
                )

                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Rate limit exceeded: {rate_limit} requests per minute",
                    headers={
                        "X-RateLimit-Limit": str(rate_info["limit"]),
                        "X-RateLimit-Remaining": str(rate_info["remaining"]),
                        "X-RateLimit-Reset": str(rate_info["reset"]),
                        "Retry-After": str(rate_info["retry_after"])
                    }
                )

            # Process the request
            response = await call_next(request)

            # Add rate limit headers to response
            response.headers["X-RateLimit-Limit"] = str(rate_info["limit"])
            response.headers["X-RateLimit-Remaining"] = str(rate_info["remaining"])
            response.headers["X-RateLimit-Reset"] = str(rate_info["reset"])

            return response

        except HTTPException:
            raise
        except Exception as exc:
            logger.error(
                "Error in rate limiting middleware",
                request_id=getattr(request.state, 'request_id', 'unknown'),
                error=str(exc),
                path=request.url.path
            )
            # Continue processing if rate limiting fails
            return await call_next(request)

    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP address from request"""
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()

        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip

        if hasattr(request, 'client') and request.client:
            return request.client.host

        return "unknown"
