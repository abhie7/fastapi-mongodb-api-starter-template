from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List, Optional
from enum import Enum


class Environment(str, Enum):
    DEV = "DEV"
    TEST = "TEST"
    PROD = "PROD"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )

    # App Configuration
    APP_ENV: Environment = Environment.DEV
    APP_NAME: str = "YCW AI API"
    APP_VERSION: str = "1.0.0"
    API_PREFIX: str = "/v1"
    DEBUG: bool = True

    # Server Configuration
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    RELOAD: bool = True
    WORKERS: int = 1

    # Database Configuration
    MONGO_URI: str = "mongodb://localhost:27017"
    MONGO_DB: str = "ycw_ai_api"
    MONGO_MIN_CONNECTIONS: int = 10
    MONGO_MAX_CONNECTIONS: int = 100

    # JWT Configuration
    JWT_ALGORITHM: str = "RS256"
    JWT_ISSUER: str = "ycw-api"
    JWT_AUDIENCE: str = "ycw-client"
    ACCESS_TOKEN_TTL: int = 900  # 15 minutes
    REFRESH_TOKEN_TTL: int = 2592000  # 30 days
    JWT_PUBLIC_KEY: str
    JWT_PRIVATE_KEY: Optional[str] = None

    # Rate Limiting
    API_RATE_LIMIT_PER_MINUTE: int = 100
    API_RATE_LIMIT_BURST: int = 10

    # CORS Configuration
    ALLOWED_CORS_ORIGINS: List[str] = Field(default_factory=lambda: [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000"
    ])
    ALLOWED_CORS_METHODS: List[str] = Field(default_factory=lambda: [
        "GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"
    ])
    ALLOWED_CORS_HEADERS: List[str] = Field(default_factory=lambda: ["*"])

    # Security Headers
    SECURITY_HSTS_MAX_AGE: int = 31536000
    SECURITY_CSP_POLICY: str = "default-src 'self'"

    # AI Provider Configuration
    AI_PROVIDER: str = "openai"
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_MAX_TOKENS: int = 4096

    # Logging Configuration
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"

    # Background Tasks
    MAX_WORKERS: int = 4
    TASK_TIMEOUT: int = 300

    # File Storage
    S3_BUCKET: Optional[str] = None
    AWS_ACCESS_KEY_ID: Optional[str] = None
    AWS_SECRET_ACCESS_KEY: Optional[str] = None
    AWS_REGION: str = "us-east-1"

    # Monitoring
    ENABLE_METRICS: bool = True
    METRICS_PATH: str = "/metrics"
    HEALTH_CHECK_PATH: str = "/health"

    @property
    def is_development(self) -> bool:
        return self.APP_ENV == Environment.DEV

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == Environment.PROD

    @property
    def is_testing(self) -> bool:
        return self.APP_ENV == Environment.TEST


# Global settings instance
settings = Settings()
