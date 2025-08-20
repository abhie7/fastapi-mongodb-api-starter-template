"""
Memory-based rate limiting middleware without Redis dependency.
Suitable for single-instance deployments or lightweight environments.
"""
import time
import asyncio
from typing import Dict, Callable, Optional, Tuple
from collections import defaultdict, deque
from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
import structlog

from ..config.settings import settings

logger = structlog.get_logger(__name__)


class MemoryRateLimiter:
    """In-memory rate limiter using sliding window algorithm"""

    def __init__(self):
        self.requests: Dict[str, deque] = defaultdict(deque)
        self.lock = asyncio.Lock()

    async def is_allowed(self, key: str, limit: int, window: int = 60) -> Tuple[bool, Dict[str, int]]:
        """
        Check if request is allowed within rate limit

        Args:
            key: Rate limiting key (user_id, IP, etc.)
            limit: Maximum requests allowed
            window: Time window in seconds (default 60)

        Returns:
            (is_allowed, rate_limit_info)
        """
        async with self.lock:
            current_time = time.time()
            window_start = current_time - window

            # Clean old requests outside the window
            while self.requests[key] and self.requests[key][0] <= window_start:
                self.requests[key].popleft()

            # Check if under limit
            current_count = len(self.requests[key])
            is_allowed = current_count < limit

            if is_allowed:
                # Add current request timestamp
                self.requests[key].append(current_time)

            # Calculate reset time (next window)
            reset_time = int(current_time + window)

            # Rate limit info
            rate_info = {
                "limit": limit,
                "remaining": max(0, limit - current_count - (1 if is_allowed else 0)),
                "reset": reset_time,
                "retry_after": window if not is_allowed else 0
            }

            return is_allowed, rate_info

    async def cleanup_old_entries(self):
        """Periodic cleanup of old entries to prevent memory leaks"""
        async with self.lock:
            current_time = time.time()
            keys_to_remove = []

            for key, timestamps in self.requests.items():
                # Remove timestamps older than 5 minutes
                while timestamps and timestamps[0] <= current_time - 300:
                    timestamps.popleft()

                # Remove empty entries
                if not timestamps:
                    keys_to_remove.append(key)

            for key in keys_to_remove:
                del self.requests[key]


# Global rate limiter instance
rate_limiter = MemoryRateLimiter()


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware with user-based limits"""

    def __init__(self, app):
        super().__init__(app)
        self.limiter = rate_limiter

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        try:
            # Get user data if available
            user_data = getattr(request.state, 'user', None)

            # Determine rate limiting key and limits
            if user_data:
                user_role = user_data.get('role', 'user')
                user_id = user_data.get('user_id')

                # Check quota limits first
                quota = user_data.get('quota', {})
                if quota.get('is_quota_exceeded'):
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail="API quota exceeded. Please upgrade your plan or wait for quota reset."
                    )

                # Set rate limit key to user ID for authenticated requests
                rate_limit_key = f"user:{user_id}"

                # Different limits based on user role
                if user_role == "premium":
                    rate_limit = settings.API_RATE_LIMIT_PER_MINUTE * 5
                elif user_role == "admin":
                    rate_limit = settings.API_RATE_LIMIT_PER_MINUTE * 10
                else:
                    rate_limit = settings.API_RATE_LIMIT_PER_MINUTE
            else:
                # Use IP-based rate limiting for unauthenticated requests
                rate_limit_key = self._get_client_ip(request)
                rate_limit = settings.API_RATE_LIMIT_PER_MINUTE // 2

            # Check rate limit
            is_allowed, rate_info = await self.limiter.is_allowed(
                key=rate_limit_key,
                limit=rate_limit,
                window=60  # 1 minute window
            )

            if not is_allowed:
                logger.warning(
                    "Rate limit exceeded",
                    request_id=getattr(request.state, 'request_id', 'unknown'),
                    client_ip=self._get_client_ip(request),
                    rate_limit_key=rate_limit_key,
                    limit=rate_limit,
                    user_id=user_data.get('user_id') if user_data else None,
                    path=request.url.path
                )

                # Return rate limit exceeded response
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
            # Re-raise HTTP exceptions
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
        # Check for forwarded headers first
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()

        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip

        # Fallback to direct connection IP
        if hasattr(request, 'client') and request.client:
            return request.client.host

        return "unknown"


class IdempotencyMiddleware(BaseHTTPMiddleware):
    """Memory-based idempotency middleware for safe POST operations"""

    def __init__(self, app, max_cache_size: int = 1000, cache_ttl: int = 300):
        super().__init__(app)
        self.cache: Dict[str, Tuple[Response, float]] = {}  # {key: (response, timestamp)}
        self.max_cache_size = max_cache_size
        self.cache_ttl = cache_ttl  # 5 minutes
        self.lock = asyncio.Lock()

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Only apply to POST requests
        if request.method != "POST":
            return await call_next(request)

        # Get idempotency key from header
        idempotency_key = request.headers.get("Idempotency-Key")

        if not idempotency_key:
            # Generate warning for missing idempotency key
            logger.warning(
                "Missing idempotency key for POST request",
                request_id=getattr(request.state, 'request_id', 'unknown'),
                path=request.url.path
            )
            return await call_next(request)

        # Check cache for existing response
        cache_key = f"idem:{idempotency_key}"

        async with self.lock:
            # Cleanup expired entries
            await self._cleanup_expired()

            # Check if response exists and is not expired
            if cache_key in self.cache:
                cached_response, timestamp = self.cache[cache_key]
                if time.time() - timestamp < self.cache_ttl:
                    logger.info(
                        "Returning cached response for idempotency key",
                        request_id=getattr(request.state, 'request_id', 'unknown'),
                        idempotency_key=idempotency_key
                    )

                    # Create new response with same content
                    return Response(
                        content=cached_response.body,
                        status_code=cached_response.status_code,
                        headers=dict(cached_response.headers),
                        media_type=cached_response.media_type
                    )
                else:
                    # Remove expired entry
                    del self.cache[cache_key]

        # Process request and cache response
        response = await call_next(request)

        # Cache successful responses (2xx status codes)
        if 200 <= response.status_code < 300:
            async with self.lock:
                # Implement LRU-style eviction if cache is full
                if len(self.cache) >= self.max_cache_size:
                    # Remove oldest entry
                    oldest_key = min(self.cache.keys(), key=lambda k: self.cache[k][1])
                    del self.cache[oldest_key]

                # Cache the response
                self.cache[cache_key] = (response, time.time())

            # Add header to indicate idempotency
            response.headers["X-Idempotency-Key"] = idempotency_key

            logger.info(
                "Cached response for idempotency key",
                request_id=getattr(request.state, 'request_id', 'unknown'),
                idempotency_key=idempotency_key,
                status_code=response.status_code
            )

        return response

    async def _cleanup_expired(self):
        """Remove expired cache entries"""
        current_time = time.time()
        expired_keys = [
            key for key, (_, timestamp) in self.cache.items()
            if current_time - timestamp >= self.cache_ttl
        ]

        for key in expired_keys:
            del self.cache[key]


# Background task for periodic cleanup
async def periodic_cleanup():
    """Periodic cleanup task for rate limiter and idempotency cache"""
    while True:
        try:
            await asyncio.sleep(300)  # Run every 5 minutes
            await rate_limiter.cleanup_old_entries()
            logger.debug("Completed periodic cleanup of rate limiter")
        except Exception as exc:
            logger.error(f"Error in periodic cleanup: {exc}")


def start_cleanup_task():
    """Start cleanup task when event loop is available"""
    try:
        task = asyncio.create_task(periodic_cleanup())
        return task
    except RuntimeError:
        # No event loop running, will be started later
        return None


# Will be started when the application starts
cleanup_task = None
