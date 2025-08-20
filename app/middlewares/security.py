"""
Security headers middleware for OWASP compliance.
"""
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from ..config.settings import settings


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to all responses"""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)

        # Security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # HSTS (only for HTTPS)
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = f"max-age={settings.SECURITY_HSTS_MAX_AGE}; includeSubDomains"

        # Content Security Policy
        if hasattr(settings, 'SECURITY_CSP_POLICY'):
            response.headers["Content-Security-Policy"] = settings.SECURITY_CSP_POLICY

        # Remove server header
        if "server" in response.headers:
            del response.headers["server"]

        return response
