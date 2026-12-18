from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List
from enum import Enum


class Environment(str, Enum):
    DEV = "DEV"
    TEST = "TEST"
    PROD = "PROD"


class Settings(BaseSettings):
    """Optimized application settings - imports all required values from .env"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )

    # Core App Configuration
    APP_ENV: Environment = Environment.DEV
    APP_NAME: str = "FastAPI Starter Kit API"
    APP_VERSION: str = "1.0.0"
    API_PREFIX: str = "/v1"

    # Server Configuration
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    RELOAD: bool = True

    # Database Configuration
    MONGO_URI: str
    MONGO_DB: str
    MONGO_MIN_CONNECTIONS: int = 1
    MONGO_MAX_CONNECTIONS: int = 10

    # Authentication Configuration
    JWT_ALGORITHM: str = "RS256"
    JWT_ISSUER: str
    JWT_AUDIENCE: str
    ACCESS_TOKEN_TTL: int = 900  # 15 minutes
    REFRESH_TOKEN_TTL: int = 2592000  # 30 days
    JWT_PUBLIC_KEY: str
    JWT_PRIVATE_KEY: str

    # Rate Limiting
    API_RATE_LIMIT_PER_MINUTE: int = 100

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

    # Security Configuration
    SECURITY_HSTS_MAX_AGE: int = 31536000
    SECURITY_CSP_POLICY: str = "default-src 'self'"

    # Logging Configuration
    LOG_LEVEL: str = "INFO"

    # Properties for environment checks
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
