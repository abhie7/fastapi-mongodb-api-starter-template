"""
Real-time logs service for Server-Sent Events streaming.
Provides live log streaming to the web dashboard.
"""
import json
import asyncio
from datetime import datetime, timedelta
from typing import AsyncGenerator, Dict, Any, Optional
from motor.motor_asyncio import AsyncIOMotorCollection
import structlog

from ..config.settings import settings

logger = structlog.get_logger(__name__)


class LogsStreamService:
    """Service for managing real-time log streaming via SSE"""

    def __init__(self, error_collection: AsyncIOMotorCollection, logs_collection: Optional[AsyncIOMotorCollection]):
        self.error_collection = error_collection
        self.logs_collection = logs_collection
        self.subscribers = set()
        self.stream_active = True
        self.last_error_check = {}  # Track last check time per subscriber
        self.last_app_check = {}    # Track last check time per subscriber

    def _format_sse_message(self, data: Dict[str, Any]) -> str:
        """Format data as Server-Sent Events message with proper event types"""
        try:
            json_data = json.dumps(data, default=str, separators=(',', ':'))
            event_type = data.get("event_type", "log")

            # Format as proper SSE message with event type
            message = f"event: {event_type}\ndata: {json_data}\n\n"
            return message

        except Exception as exc:
            logger.error(f"Error formatting SSE message: {exc}")
            error_data = json.dumps({
                'error': 'Failed to format message',
                'timestamp': datetime.utcnow().isoformat(),
                'event_type': 'error'
            }, separators=(',', ':'))
            return f"event: error\ndata: {error_data}\n\n"

    async def add_subscriber(self) -> AsyncGenerator[str, None]:
        """Add a new SSE subscriber and stream logs"""
        subscriber_id = id(asyncio.current_task())
        self.subscribers.add(subscriber_id)

        # Initialize timestamp tracking for this subscriber
        current_time = datetime.utcnow()
        self.last_error_check[subscriber_id] = current_time
        self.last_app_check[subscriber_id] = current_time

        try:
            logger.info(f"New log stream subscriber: {subscriber_id}")

            # Send initial connection message
            yield self._format_sse_message({
                "timestamp": datetime.utcnow().isoformat(),
                "level": "info",
                "message": "Connected to log stream",
                "event_type": "connection",
                "environment": settings.APP_ENV,
                "subscriber_id": subscriber_id
            })

            # Stream recent logs first
            log_count = 0
            async for log_entry in self._get_recent_logs(limit=50):
                if subscriber_id not in self.subscribers:
                    break
                yield self._format_sse_message(log_entry)
                log_count += 1

                # Add small delay every 10 messages to prevent overwhelming
                if log_count % 10 == 0:
                    await asyncio.sleep(0.1)

            # Send message indicating recent logs are complete
            yield self._format_sse_message({
                "timestamp": datetime.utcnow().isoformat(),
                "level": "info",
                "message": f"Sent {log_count} recent logs, switching to real-time mode",
                "event_type": "info",
                "logs_sent": log_count
            })

            # Stream real-time logs
            while subscriber_id in self.subscribers and self.stream_active:
                try:
                    logs_sent = False

                    # Check for new error logs
                    async for error_log in self._get_new_error_logs(subscriber_id):
                        if subscriber_id not in self.subscribers:
                            break
                        yield self._format_sse_message(error_log)
                        logs_sent = True
                        await asyncio.sleep(0.01)

                    # Check for new application logs
                    async for app_log in self._get_new_app_logs(subscriber_id):
                        if subscriber_id not in self.subscribers:
                            break
                        yield self._format_sse_message(app_log)
                        logs_sent = True
                        await asyncio.sleep(0.01)

                    # Send keep-alive message if no logs were sent
                    if not logs_sent:
                        yield self._format_sse_message({
                            "timestamp": datetime.utcnow().isoformat(),
                            "level": "debug",
                            "message": "Stream active",
                            "event_type": "keepalive",
                            "active_subscribers": len(self.subscribers)
                        })

                    # Wait before next check
                    await asyncio.sleep(5.0)  # Increased from 2.0 to reduce frequency

                except Exception as exc:
                    logger.error(f"Error in log streaming: {exc}")
                    yield self._format_sse_message({
                        "timestamp": datetime.utcnow().isoformat(),
                        "level": "error",
                        "message": f"Streaming error: {str(exc)}",
                        "event_type": "stream_error"
                    })
                    await asyncio.sleep(5.0)

        except asyncio.CancelledError:
            logger.info(f"Log stream cancelled for subscriber: {subscriber_id}")
        except Exception as exc:
            logger.error(f"Unexpected error in log streaming: {exc}")
        finally:
            self.subscribers.discard(subscriber_id)
            self.last_error_check.pop(subscriber_id, None)
            self.last_app_check.pop(subscriber_id, None)
            logger.info(f"Log stream subscriber disconnected: {subscriber_id}")

    async def _get_recent_logs(self, limit: int = 50) -> AsyncGenerator[Dict[str, Any], None]:
        """Get recent logs from MongoDB collections"""
        try:
            # Get recent errors
            cursor = self.error_collection.find().sort("timestamp", -1).limit(limit // 2)
            async for error_doc in cursor:
                yield {
                    "timestamp": error_doc.get("timestamp", datetime.utcnow()).isoformat(),
                    "level": "error",
                    "message": error_doc.get("error_message", "Unknown error"),
                    "event_type": "error",
                    "request_id": error_doc.get("request_id"),
                    "user_id": error_doc.get("user_data", {}).get("user_id") if error_doc.get("user_data") else None,
                    "path": error_doc.get("request_data", {}).get("path"),
                    "method": error_doc.get("request_data", {}).get("method"),
                    "status_code": error_doc.get("status_code"),
                    "error_type": error_doc.get("error_type"),
                    "environment": error_doc.get("environment", settings.APP_ENV)
                }

            # Get recent application logs if available
            if self.logs_collection is not None:
                cursor = self.logs_collection.find().sort("timestamp", -1).limit(limit // 2)
                async for log_doc in cursor:
                    yield {
                        "timestamp": log_doc.get("timestamp", datetime.utcnow()).isoformat(),
                        "level": log_doc.get("level", "info"),
                        "message": log_doc.get("message", ""),
                        "event_type": log_doc.get("event_type", "application"),
                        "request_id": log_doc.get("request_id"),
                        "user_id": log_doc.get("user_id"),
                        "path": log_doc.get("path"),
                        "method": log_doc.get("method"),
                        "status_code": log_doc.get("status_code"),
                        "environment": settings.APP_ENV
                    }
        except Exception as exc:
            logger.error(f"Error fetching recent logs: {exc}")

    async def _get_new_error_logs(self, subscriber_id: int) -> AsyncGenerator[Dict[str, Any], None]:
        """Get new error logs since last check for this subscriber"""
        try:
            last_check = self.last_error_check.get(subscriber_id, datetime.utcnow() - timedelta(minutes=1))
            current_time = datetime.utcnow()

            cursor = self.error_collection.find({
                "timestamp": {"$gt": last_check, "$lte": current_time}
            }).sort("timestamp", 1)  # Ascending order to get oldest first

            count = 0
            async for error_doc in cursor:
                yield {
                    "timestamp": error_doc.get("timestamp", datetime.utcnow()).isoformat(),
                    "level": "error",
                    "message": error_doc.get("error_message", "Unknown error"),
                    "event_type": "error",
                    "request_id": error_doc.get("request_id"),
                    "user_id": error_doc.get("user_data", {}).get("user_id") if error_doc.get("user_data") else None,
                    "path": error_doc.get("request_data", {}).get("path"),
                    "method": error_doc.get("request_data", {}).get("method"),
                    "status_code": error_doc.get("status_code"),
                    "error_type": error_doc.get("error_type"),
                    "environment": error_doc.get("environment", settings.APP_ENV),
                    "traceback": error_doc.get("traceback") if settings.is_development else None
                }
                count += 1

            # Update last check time for this subscriber
            self.last_error_check[subscriber_id] = current_time

            if count > 0:
                logger.info(f"Sent {count} new error logs to subscriber {subscriber_id}")

        except Exception as exc:
            logger.error(f"Error fetching new error logs: {exc}")

    async def _get_new_app_logs(self, subscriber_id: int) -> AsyncGenerator[Dict[str, Any], None]:
        """Get new application logs since last check for this subscriber"""
        try:
            if self.logs_collection is None:
                return

            last_check = self.last_app_check.get(subscriber_id, datetime.utcnow() - timedelta(minutes=1))
            current_time = datetime.utcnow()

            cursor = self.logs_collection.find({
                "timestamp": {"$gt": last_check, "$lte": current_time}
            }).sort("timestamp", 1)  # Ascending order to get oldest first

            count = 0
            async for log_doc in cursor:
                yield {
                    "timestamp": log_doc.get("timestamp", datetime.utcnow()).isoformat(),
                    "level": log_doc.get("level", "info"),
                    "message": log_doc.get("message", ""),
                    "event_type": log_doc.get("event_type", "application"),
                    "request_id": log_doc.get("request_id"),
                    "user_id": log_doc.get("user_id"),
                    "path": log_doc.get("path"),
                    "method": log_doc.get("method"),
                    "status_code": log_doc.get("status_code"),
                    "environment": settings.APP_ENV
                }
                count += 1

            # Update last check time for this subscriber
            self.last_app_check[subscriber_id] = current_time

            if count > 0:
                logger.info(f"Sent {count} new app logs to subscriber {subscriber_id}")

        except Exception as exc:
            logger.error(f"Error fetching new application logs: {exc}")

    async def broadcast_log(self, log_data: Dict[str, Any]):
        """Broadcast a log entry to all subscribers (future enhancement)"""
        # This can be used to broadcast live application logs
        # Currently, we're polling from MongoDB, but this could be used
        # for immediate broadcasting of log events
        pass

    def stop_streaming(self):
        """Stop all log streaming"""
        self.stream_active = False
        self.subscribers.clear()
        logger.info("Log streaming stopped")

    async def get_log_statistics(self) -> Dict[str, Any]:
        """Get log statistics for the dashboard"""
        try:
            # Error statistics
            error_count = await self.error_collection.count_documents({})
            recent_errors = await self.error_collection.count_documents({
                "timestamp": {"$gte": datetime.utcnow() - timedelta(hours=24)}
            })

            # Error breakdown by type
            error_pipeline = [
                {"$group": {"_id": "$error_type", "count": {"$sum": 1}}},
                {"$sort": {"count": -1}},
                {"$limit": 10}
            ]
            error_types = []
            async for result in self.error_collection.aggregate(error_pipeline):
                error_types.append({
                    "type": result["_id"],
                    "count": result["count"]
                })

            # User activity (from error logs - could be expanded)
            user_pipeline = [
                {"$match": {"user_data.user_id": {"$exists": True, "$ne": None}}},
                {"$group": {"_id": "$user_data.user_id", "count": {"$sum": 1}}},
                {"$sort": {"count": -1}},
                {"$limit": 10}
            ]
            active_users = []
            async for result in self.error_collection.aggregate(user_pipeline):
                active_users.append({
                    "user_id": result["_id"],
                    "error_count": result["count"]
                })

            return {
                "total_errors": error_count,
                "recent_errors": recent_errors,
                "error_types": error_types,
                "active_users": active_users,
                "active_subscribers": len(self.subscribers),
                "last_updated": datetime.utcnow().isoformat()
            }

        except Exception as exc:
            logger.error(f"Error getting log statistics: {exc}")
            return {
                "error": "Failed to get statistics",
                "active_subscribers": len(self.subscribers),
                "last_updated": datetime.utcnow().isoformat()
            }


# Global logs service instance
logs_service: Optional[LogsStreamService] = None


def init_logs_service(error_collection: AsyncIOMotorCollection, logs_collection: Optional[AsyncIOMotorCollection] = None):
    """Initialize the global logs streaming service"""
    global logs_service
    logs_service = LogsStreamService(error_collection, logs_collection)
    logger.info("Logs streaming service initialized")
    return logs_service


def get_logs_service() -> Optional[LogsStreamService]:
    """Get the global logs streaming service"""
    return logs_service
