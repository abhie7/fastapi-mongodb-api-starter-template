from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging

from .config.settings import settings
from .db.mongo import database
from .middlewares.logging import RequestLoggingMiddleware
from .middlewares.auth import AuthenticationMiddleware
from .middlewares.rate_limit import RateLimitMiddleware
from .middlewares.security import SecurityHeadersMiddleware
from .middlewares.error import ErrorMiddleware
from .routes.v1 import auth
from .services.health import HealthCheckService

# Configure logging
logging.basicConfig(level=getattr(logging, settings.LOG_LEVEL.upper()))
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")

    try:
        # Connect to MongoDB
        await database.connect()
        logger.info("Connected to MongoDB successfully")

        yield

    except Exception as e:
        logger.error(f"Failed to start application: {str(e)}")
        raise
    finally:
        # Shutdown
        logger.info(f"Shutting down {settings.APP_NAME}...")
        await database.disconnect()
        logger.info("Application shutdown completed")


def create_app() -> FastAPI:
    """Application factory"""

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Optimized FastAPI + MongoDB API with authentication and monitoring",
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

    # Add custom middlewares (order matters!)
    app.add_middleware(ErrorMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestLoggingMiddleware)  # Now includes request ID
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(AuthenticationMiddleware)

    # Health check endpoint
    @app.get("/health")
    async def health_check():
        """Health check endpoint"""
        service = HealthCheckService()
        return {
            "status": "healthy",
            "version": settings.APP_VERSION,
            "environment": settings.APP_ENV,
            "message": f"{settings.APP_NAME} is running",
            "health": await service.get_system_health()
        }

    # Root endpoint
    @app.get("/")
    async def root():
        """Root endpoint"""
        return {
            "message": f"Welcome to {settings.APP_NAME}",
            "version": settings.APP_VERSION,
            "docs": "/docs" if settings.is_development else "Not available in production",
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