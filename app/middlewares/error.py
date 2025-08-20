"""
Error middleware for comprehensive error tracking and logging to MongoDB.
"""
import traceback
import uuid
from datetime import datetime
from typing import Any, Dict, Optional
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from motor.motor_asyncio import AsyncIOMotorCollection
import structlog

from ..config.settings import settings

logger = structlog.get_logger(__name__)


class ErrorDocument:
    """MongoDB document structure for error logging"""

    def __init__(
        self,
        error_id: str,
        request_id: str,
        timestamp: datetime,
        environment: str,
        error_type: str,
        error_message: str,
        traceback_info: str,
        request_data: Dict[str, Any],
        user_data: Optional[Dict[str, Any]] = None,
        status_code: int = 500,
        metadata: Optional[Dict[str, Any]] = None
    ):
        self.error_id = error_id
        self.request_id = request_id
        self.timestamp = timestamp
        self.environment = environment
        self.error_type = error_type
        self.error_message = error_message
        self.traceback = traceback_info
        self.request_data = request_data
        self.user_data = user_data
        self.status_code = status_code
        self.metadata = metadata or {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to MongoDB document format"""
        return {
            "error_id": self.error_id,
            "request_id": self.request_id,
            "timestamp": self.timestamp,
            "environment": self.environment,
            "error_type": self.error_type,
            "error_message": self.error_message,
            "traceback": self.traceback,
            "request_data": self.request_data,
            "user_data": self.user_data,
            "status_code": self.status_code,
            "metadata": self.metadata
        }


class ErrorMiddleware(BaseHTTPMiddleware):
    """Middleware for comprehensive error handling and MongoDB logging"""

    def __init__(self, app, error_collection: Optional[AsyncIOMotorCollection] = None):
        super().__init__(app)
        self.error_collection = error_collection

    async def dispatch(self, request: Request, call_next):
        """Handle errors and log to MongoDB"""
        try:
            # Execute request
            response = await call_next(request)
            return response

        except Exception as exc:
            # Generate unique error ID
            error_id = str(uuid.uuid4())

            # Get request ID from state (set by request_id middleware)
            request_id = getattr(request.state, 'request_id', 'unknown')

            # Get user data if available (set by auth middleware)
            user_data = getattr(request.state, 'user', None)

            # Extract request data
            request_data = await self._extract_request_data(request)

            # Get traceback info
            traceback_info = traceback.format_exc()

            # Determine error type and status code
            error_type = type(exc).__name__
            status_code = getattr(exc, 'status_code', 500)
            error_message = str(exc)

            # Create error document
            error_doc = ErrorDocument(
                error_id=error_id,
                request_id=request_id,
                timestamp=datetime.utcnow(),
                environment=settings.APP_ENV,
                error_type=error_type,
                error_message=error_message,
                traceback_info=traceback_info,
                request_data=request_data,
                user_data=user_data,
                status_code=status_code,
                metadata={
                    "user_agent": request.headers.get("user-agent"),
                    "client_ip": self._get_client_ip(request),
                    "path": str(request.url.path),
                    "method": request.method,
                    "query_params": dict(request.query_params)
                }
            )

            # Log to MongoDB (async, non-blocking)
            if self.error_collection:
                try:
                    await self.error_collection.insert_one(error_doc.to_dict())
                except Exception as mongo_exc:
                    logger.error(
                        "Failed to log error to MongoDB",
                        error_id=error_id,
                        mongo_error=str(mongo_exc),
                        original_error=error_message
                    )

            # Log to application logger
            logger.error(
                "Unhandled exception occurred",
                error_id=error_id,
                request_id=request_id,
                error_type=error_type,
                error_message=error_message,
                status_code=status_code,
                path=str(request.url.path),
                method=request.method,
                user_id=user_data.get('user_id') if user_data else None,
                traceback=traceback_info if settings.is_development else None
            )

            # Prepare error response
            error_response = {
                "error": "Internal Server Error",
                "error_id": error_id,
                "request_id": request_id,
                "timestamp": error_doc.timestamp.isoformat()
            }

            # Include additional details in development
            if settings.is_development:
                error_response.update({
                    "error_type": error_type,
                    "error_message": error_message,
                    "traceback": traceback_info.split('\n')
                })
            else:
                error_response["detail"] = "An internal server error occurred. Please contact support with the error ID."

            # Return JSON error response
            return JSONResponse(
                status_code=status_code,
                content=error_response,
                headers={
                    "X-Error-ID": error_id,
                    "X-Request-ID": request_id
                }
            )

    async def _extract_request_data(self, request: Request) -> Dict[str, Any]:
        """Safely extract request data for logging"""
        try:
            # Get basic request info
            data = {
                "method": request.method,
                "url": str(request.url),
                "path": request.url.path,
                "query_params": dict(request.query_params),
                "headers": dict(request.headers),
                "path_params": getattr(request, 'path_params', {}),
            }

            # Safely get request body for POST/PUT requests
            if request.method in ["POST", "PUT", "PATCH"]:
                try:
                    # Try to get JSON body
                    if request.headers.get("content-type", "").startswith("application/json"):
                        body = await request.json()
                        # Remove sensitive fields
                        if isinstance(body, dict):
                            sensitive_fields = {'password', 'token', 'secret', 'key'}
                            data["body"] = {
                                k: v if k.lower() not in sensitive_fields else "[REDACTED]"
                                for k, v in body.items()
                            }
                    else:
                        data["body"] = "[NON-JSON BODY]"
                except Exception:
                    data["body"] = "[BODY_PARSE_ERROR]"

            # Remove sensitive headers
            sensitive_headers = {'authorization', 'x-api-key', 'cookie', 'x-auth-token'}
            if 'headers' in data:
                data['headers'] = {
                    k: v if k.lower() not in sensitive_headers else "[REDACTED]"
                    for k, v in data['headers'].items()
                }

            return data

        except Exception as exc:
            logger.warning(f"Failed to extract request data: {str(exc)}")
            return {
                "method": getattr(request, 'method', 'UNKNOWN'),
                "path": getattr(request.url, 'path', 'UNKNOWN') if hasattr(request, 'url') else 'UNKNOWN',
                "extraction_error": str(exc)
            }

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


# Global error collection reference
error_collection: Optional[AsyncIOMotorCollection] = None


def set_error_collection(collection: AsyncIOMotorCollection):
    """Set the MongoDB collection for error logging"""
    global error_collection
    error_collection = collection


def create_error_middleware(app, collection: Optional[AsyncIOMotorCollection] = None):
    """Factory function to create error middleware with MongoDB collection"""
    return ErrorMiddleware(app, collection or error_collection)
