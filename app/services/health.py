"""
Health check service for comprehensive system monitoring
"""
from datetime import datetime, timezone
from typing import Dict, Any
import psutil
from ..db.mongo import database
from ..config.settings import settings


class HealthCheckService:
    """Comprehensive health check service"""

    @staticmethod
    async def get_system_health() -> Dict[str, Any]:
        """Get comprehensive system health information"""
        health_data = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "healthy",
            "checks": {}
        }

        # Database health
        try:
            db_healthy = await database.health_check()
            health_data["checks"]["database"] = {
                "status": "healthy" if db_healthy else "unhealthy",
                "connected": database.is_connected,
                "response_time_ms": await HealthCheckService._get_db_response_time()
            }
        except Exception as e:
            health_data["checks"]["database"] = {
                "status": "unhealthy",
                "error": str(e),
                "connected": False
            }
            health_data["status"] = "unhealthy"

        # System metrics
        try:
            health_data["checks"]["system"] = {
                "status": "healthy",
                "cpu_percent": psutil.cpu_percent(interval=1),
                "memory": {
                    "percent": psutil.virtual_memory().percent,
                    "available_gb": round(psutil.virtual_memory().available / (1024**3), 2),
                    "used_gb": round(psutil.virtual_memory().used / (1024**3), 2)
                },
                "disk": {
                    "percent": psutil.disk_usage('/').percent,
                    "free_gb": round(psutil.disk_usage('/').free / (1024**3), 2)
                }
            }

            # Check if system resources are critical
            if (psutil.virtual_memory().percent > 90 or
                psutil.disk_usage('/').percent > 90 or
                psutil.cpu_percent(interval=1) > 95):
                health_data["checks"]["system"]["status"] = "warning"

        except Exception as e:
            health_data["checks"]["system"] = {
                "status": "error",
                "error": str(e)
            }

        # Application info
        health_data["checks"]["application"] = {
            "status": "healthy",
            "name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "environment": settings.APP_ENV,
            "uptime_seconds": HealthCheckService._get_uptime()
        }

        return health_data

    @staticmethod
    async def _get_db_response_time() -> float:
        """Measure database response time"""
        try:
            import time
            start = time.time()
            await database.client.admin.command('ping')
            return round((time.time() - start) * 1000, 2)
        except Exception:
            return -1

    @staticmethod
    def _get_uptime() -> int:
        """Get application uptime in seconds"""
        try:
            import time
            return int(time.time() - psutil.Process().create_time())
        except Exception:
            return -1

health_service = HealthCheckService()