from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
import logging
import asyncio
from datetime import datetime

from .config.settings import settings
from .db.mongo import MongoManager
from .middlewares.request_id import RequestIDMiddleware
from .middlewares.logging import RequestLoggingMiddleware
from .middlewares.auth import AuthenticationMiddleware
from .middlewares.rate_limit import RateLimitMiddleware, IdempotencyMiddleware, start_cleanup_task
from .middlewares.security import SecurityHeadersMiddleware
from .middlewares.error import ErrorMiddleware, set_error_collection
from .services.logs import init_logs_service, get_logs_service
from .routes.v1 import auth

# Configure logging
logging.basicConfig(level=getattr(logging, settings.LOG_LEVEL.upper()))
logger = logging.getLogger(__name__)


# Global database manager
mongo_manager = MongoManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    logger.info(f"Starting YCW AI API v{settings.APP_VERSION}")
    logger.info(f"Environment: {settings.APP_ENV}")

    try:
        # Connect to MongoDB
        await mongo_manager.connect()
        logger.info("Connected to MongoDB successfully")

        # Initialize error logging collection
        error_collection = mongo_manager.get_collection("errors")
        logs_collection = mongo_manager.get_collection("logs")  # Optional application logs

        # Set up error middleware collection
        set_error_collection(error_collection)

        # Initialize logs streaming service
        init_logs_service(error_collection, logs_collection)

        # Start background cleanup task
        start_cleanup_task()

        # Create indexes for error collection
        await error_collection.create_index("timestamp")
        await error_collection.create_index("request_id")
        await error_collection.create_index("error_type")
        await error_collection.create_index("environment")
        await error_collection.create_index([("timestamp", -1), ("level", 1)])

        logger.info("Error logging and streaming services initialized")
        logger.info("Application startup completed successfully")

        yield

    except Exception as e:
        logger.error(f"Failed to start application: {str(e)}")
        raise
    finally:
        # Shutdown
        logger.info("Shutting down YCW AI API...")

        # Stop log streaming
        logs_service = get_logs_service()
        if logs_service:
            logs_service.stop_streaming()

        # Disconnect from MongoDB
        await mongo_manager.disconnect()
        logger.info("Application shutdown completed")


def create_app() -> FastAPI:
    """Application factory"""

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Production-grade FastAPI + MongoDB AI API with advanced authentication, error tracking, and real-time monitoring",
        docs_url="/docs" if settings.is_development else None,
        redoc_url="/redoc" if settings.is_development else None,
        openapi_url="/openapi.json" if settings.is_development else None,
        lifespan=lifespan
    )

    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=settings.ALLOWED_CORS_METHODS,
        allow_headers=settings.ALLOWED_CORS_HEADERS,
    )

    # Add custom middlewares in order (order matters!)
    # 1. Error handling (should be first to catch all errors)
    app.add_middleware(ErrorMiddleware)

    # 2. Security headers
    app.add_middleware(SecurityHeadersMiddleware)

    # 3. Request ID generation
    app.add_middleware(RequestIDMiddleware)

    # 4. Request logging
    app.add_middleware(RequestLoggingMiddleware)

    # 5. Rate limiting (moved before auth to avoid issues with unauthenticated requests)
    app.add_middleware(RateLimitMiddleware)

    # 6. Authentication
    app.add_middleware(AuthenticationMiddleware)

    # 7. Idempotency
    app.add_middleware(IdempotencyMiddleware, max_cache_size=1000, cache_ttl=300)

    # Serve static files (templates)
    try:
        from pathlib import Path
        templates_path = Path(__file__).parent.parent / "templates"
        if templates_path.exists():
            app.mount("/static", StaticFiles(directory=str(templates_path)), name="static")
    except Exception as exc:
        logger.warning(f"Could not mount static files: {exc}")

    # Exception handlers (these are now mostly handled by ErrorMiddleware, but kept for completeness)
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        """Handle FastAPI HTTP exceptions"""
        logger.warning(f"HTTP exception on {request.url.path}: {exc.status_code} - {exc.detail}")
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": "HTTP Error",
                "detail": exc.detail,
                "request_id": getattr(request.state, 'request_id', 'unknown')
            }
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        """Handle validation errors"""
        logger.warning(f"Validation error on {request.url.path}: {exc.errors()}")
        return JSONResponse(
            status_code=422,
            content={
                "error": "Validation Error",
                "detail": exc.errors(),
                "request_id": getattr(request.state, 'request_id', 'unknown')
            }
        )

    @app.exception_handler(StarletteHTTPException)
    async def starlette_exception_handler(request: Request, exc: StarletteHTTPException):
        """Handle Starlette HTTP exceptions"""
        logger.warning(f"Starlette HTTP exception on {request.url.path}: {exc.status_code} - {exc.detail}")
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": "HTTP Error",
                "detail": exc.detail,
                "request_id": getattr(request.state, 'request_id', 'unknown')
            }
        )

    # Dashboard and monitoring endpoints
    @app.get("/")
    async def dashboard():
        """Serve the logs dashboard"""
        try:
            from pathlib import Path
            index_path = Path(__file__).parent.parent / "templates" / "index.html"
            if index_path.exists():
                with open(index_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                return JSONResponse(content={"redirect": "/dashboard"})
            else:
                return JSONResponse(content={
                    "message": "YCW AI API Dashboard",
                    "version": settings.APP_VERSION,
                    "docs": "/docs",
                    "dashboard": "Dashboard not available (template not found)"
                })
        except Exception as exc:
            logger.error(f"Error serving dashboard: {exc}")
            return JSONResponse(content={
                "message": "YCW AI API is running",
                "version": settings.APP_VERSION,
                "docs": "/docs"
            })

    @app.get("/dashboard")
    async def serve_dashboard():
        """Serve the HTML dashboard"""
        try:
            from pathlib import Path
            from fastapi.responses import HTMLResponse

            index_path = Path(__file__).parent.parent / "templates" / "index.html"
            if index_path.exists():
                with open(index_path, 'r', encoding='utf-8') as f:
                    html_content = f.read()
                return HTMLResponse(content=html_content)
            else:
                return HTMLResponse(content="<h1>Dashboard not found</h1>")
        except Exception as exc:
            from fastapi.responses import HTMLResponse
            logger.error(f"Error serving dashboard: {exc}")
            return HTMLResponse(content="<h1>Error loading dashboard</h1>")

    @app.get("/logs-stream")
    async def stream_logs():
        """Server-Sent Events endpoint for real-time logs"""
        logs_service = get_logs_service()
        if not logs_service:
            return JSONResponse(
                status_code=503,
                content={"error": "Logs service not available"}
            )

        async def generate():
            try:
                # Send initial SSE connection message
                yield "retry: 10000\n"
                yield "event: connected\n"
                yield f"data: {{'status': 'connected', 'timestamp': '{datetime.utcnow().isoformat()}'}}\n\n"

                async for message in logs_service.add_subscriber():
                    yield message

            except asyncio.CancelledError:
                logger.info("Log stream cancelled by client")
                yield f"event: disconnected\ndata: {{'status': 'disconnected', 'timestamp': '{datetime.utcnow().isoformat()}'}}\n\n"
            except Exception as exc:
                logger.error(f"Error in log stream: {exc}")
                yield f"event: error\ndata: {{'error': 'Stream error: {str(exc)}', 'timestamp': '{datetime.utcnow().isoformat()}'}}\n\n"

        return StreamingResponse(
            generate(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Headers": "Cache-Control",
                "X-Accel-Buffering": "no",  # Disable nginx buffering
                "Transfer-Encoding": "chunked"  # Ensure chunked encoding
            }
        )

    @app.get("/api/stats")
    async def get_stats():
        """Get application statistics"""
        logs_service = get_logs_service()
        if logs_service:
            stats = await logs_service.get_log_statistics()
        else:
            stats = {"error": "Logs service not available"}

        return {
            "app_name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "environment": settings.APP_ENV,
            "status": "operational",
            "logs": stats
        }

    # Health check endpoint
    @app.get("/health")
    async def health_check():
        """Health check endpoint"""
        # Check MongoDB connection
        mongo_status = "connected" if mongo_manager.client else "disconnected"

        # Check logs service
        logs_service = get_logs_service()
        logs_status = "active" if logs_service and logs_service.stream_active else "inactive"

        return {
            "status": "healthy",
            "version": settings.APP_VERSION,
            "environment": settings.APP_ENV,
            "message": "YCW AI API is running",
            "services": {
                "mongodb": mongo_status,
                "logs_streaming": logs_status
            }
        }

    # Favicon endpoint to prevent 404 errors
    @app.get("/favicon.ico")
    async def favicon():
        """Handle favicon requests"""
        return JSONResponse(status_code=204, content=None)

    # Metrics endpoint (if enabled)
    if settings.ENABLE_METRICS:
        @app.get("/metrics")
        async def get_metrics():
            """Enhanced metrics endpoint"""
            logs_service = get_logs_service()
            stats = await logs_service.get_log_statistics() if logs_service else {}

            return {
                "app_name": settings.APP_NAME,
                "version": settings.APP_VERSION,
                "environment": settings.APP_ENV,
                "status": "operational",
                "mongodb": {
                    "status": "connected" if mongo_manager.client else "disconnected",
                    "database": settings.MONGO_DB
                },
                "logs": stats
            }

    # Include routers
    app.include_router(auth.router, prefix=settings.API_PREFIX)

    return app


# Create app instance
app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.RELOAD,
        log_level=settings.LOG_LEVEL.lower(),
        access_log=True,
    )