import hashlib
import hmac
import time
from typing import Optional, Dict, Any
from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
import structlog
import jwt
from jwt import PyJWTError

from ..config.settings import settings
from ..models.user import User, RefreshToken

logger = structlog.get_logger(__name__)


class AuthenticationMiddleware(BaseHTTPMiddleware):
    """Middleware for JWT token validation and user context injection"""

    # Routes that don't require authentication
    EXEMPT_PATHS = {
        "/",
        "/health",
        "/dashboard",
        "/logs-stream",
        "/api/stats",
        "/metrics",
        "/favicon.ico",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/static",
        f"{settings.API_PREFIX}/auth/login",
        f"{settings.API_PREFIX}/auth/register",
        f"{settings.API_PREFIX}/auth/refresh",
        f"{settings.API_PREFIX}/auth/forgot-password",
        f"{settings.API_PREFIX}/auth/reset-password",
    }

    async def dispatch(self, request: Request, call_next) -> Response:
        # Skip authentication for exempt paths and static files
        if (request.url.path in self.EXEMPT_PATHS or
            request.url.path.startswith("/static/")):
            return await call_next(request)

        # Extract token from headers
        auth_header = request.headers.get("Authorization")
        api_key = request.headers.get("X-API-Key")

        user_data = None
        auth_method = None

        try:
            if auth_header and auth_header.startswith("Bearer "):
                # JWT Authentication
                token = auth_header.split(" ")[1]
                user_data = await self._validate_jwt_token(token)
                auth_method = "jwt"

            elif api_key:
                # API Key Authentication
                user_data = await self._validate_api_key(api_key)
                auth_method = "api_key"

            else:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Authentication required",
                    headers={"WWW-Authenticate": "Bearer"}
                )

            if not user_data:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid authentication credentials"
                )

            # Inject user data into request state
            request.state.user = user_data
            request.state.auth_method = auth_method

            # Log authentication success
            logger.info(
                "Authentication successful",
                request_id=getattr(request.state, 'request_id', 'unknown'),
                user_id=user_data.get('user_id'),
                auth_method=auth_method,
                path=request.url.path
            )

        except HTTPException:
            raise
        except Exception as e:
            logger.error(
                "Authentication error",
                request_id=getattr(request.state, 'request_id', 'unknown'),
                error=str(e),
                path=request.url.path
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication failed"
            )

        return await call_next(request)

    async def _validate_jwt_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Validate JWT access token and return user data"""
        try:
            # Decode JWT token
            payload = jwt.decode(
                token,
                settings.JWT_PUBLIC_KEY,
                algorithms=[settings.JWT_ALGORITHM],
                audience=settings.JWT_AUDIENCE,
                issuer=settings.JWT_ISSUER
            )

            # Extract user information
            user_id = payload.get("sub")
            if not user_id:
                return None

            # Get user from database
            user = await User.get(user_id)
            if not user or user.status != "active":
                return None

            # Return user context data
            return {
                "user_id": str(user.id),
                "email": user.email,
                "username": user.username,
                "role": user.role,
                "permissions": user.permissions,
                "quota": {
                    "requests_remaining": user.quota.requests_remaining,
                    "tokens_remaining": user.quota.tokens_remaining,
                    "is_quota_exceeded": user.quota.is_quota_exceeded
                },
                "jwt_payload": payload
            }

        except PyJWTError as e:
            logger.warning(f"JWT validation failed: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"Token validation error: {str(e)}")
            return None

    async def _validate_api_key(self, api_key: str) -> Optional[Dict[str, Any]]:
        """Validate API key and return user data"""
        try:
            # Hash the provided API key
            api_key_hash = hashlib.sha256(api_key.encode()).hexdigest()

            # Find user by API key hash
            user = await User.find_one(User.api_key_hash == api_key_hash)
            if not user or user.status != "active":
                return None

            # Return user context data
            return {
                "user_id": str(user.id),
                "email": user.email,
                "username": user.username,
                "role": user.role,
                "permissions": user.permissions,
                "quota": {
                    "requests_remaining": user.quota.requests_remaining,
                    "tokens_remaining": user.quota.tokens_remaining,
                    "is_quota_exceeded": user.quota.is_quota_exceeded
                }
            }

        except Exception as e:
            logger.error(f"API key validation error: {str(e)}")
            return None


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to all responses"""

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)

        # Add security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # HSTS for production
        if not settings.is_development:
            response.headers["Strict-Transport-Security"] = f"max-age={settings.SECURITY_HSTS_MAX_AGE}; includeSubDomains"

        # CSP header
        if settings.SECURITY_CSP_POLICY:
            response.headers["Content-Security-Policy"] = settings.SECURITY_CSP_POLICY

        return response
