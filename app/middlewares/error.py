"""
Simplified error middleware for basic error handling and logging.
"""
import traceback
import uuid
from datetime import datetime
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
import structlog

from ..config.settings import settings

logger = structlog.get_logger(__name__)


class ErrorMiddleware(BaseHTTPMiddleware):
    """Simplified middleware for error handling and logging"""

    async def dispatch(self, request: Request, call_next):
        """Handle errors and log them"""
        try:
            response = await call_next(request)
            return response

        except Exception as exc:
            # Generate unique error ID
            error_id = str(uuid.uuid4())

            # Get request ID from state
            request_id = getattr(request.state, 'request_id', 'unknown')

            # Get user info if available
            user_info = getattr(request.state, 'user', {})
            user_id = user_info.get('user_id', 'anonymous')

            # Determine error type and status code
            error_type = type(exc).__name__
            status_code = getattr(exc, 'status_code', 500)
            error_message = str(exc)

            # Log the error
            logger.error(
                "Request error",
                error_id=error_id,
                request_id=request_id,
                user_id=user_id,
                error_type=error_type,
                error_message=error_message,
                status_code=status_code,
                path=request.url.path,
                method=request.method,
                environment=settings.APP_ENV,
                timestamp=datetime.utcnow().isoformat(),
                traceback=traceback.format_exc() if settings.is_development else None
            )

            # Return error response
            return JSONResponse(
                status_code=status_code,
                content={
                    "error": error_type,
                    "message": error_message,
                    "error_id": error_id,
                    "request_id": request_id,
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )
