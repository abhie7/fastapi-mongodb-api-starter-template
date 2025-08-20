from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from enum import Enum
from pydantic import Field, EmailStr, field_validator
from beanie import Document
from pymongo import IndexModel


class UserRole(str, Enum):
    ADMIN = "admin"
    USER = "user"
    PREMIUM = "premium"


class UserStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"


class APIQuota(Document):
    """API usage quota tracking"""
    requests_made: int = Field(default=0, description="Number of requests made")
    requests_limit: int = Field(default=1000, description="Request limit per period")
    tokens_used: int = Field(default=0, description="AI tokens consumed")
    tokens_limit: int = Field(default=100000, description="Token limit per period")
    period_start: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    period_end: datetime = Field(default_factory=lambda: datetime.now(timezone.utc) + timedelta(days=30))

    @property
    def requests_remaining(self) -> int:
        return max(0, self.requests_limit - self.requests_made)

    @property
    def tokens_remaining(self) -> int:
        return max(0, self.tokens_limit - self.tokens_used)

    @property
    def is_quota_exceeded(self) -> bool:
        return self.requests_made >= self.requests_limit or self.tokens_used >= self.tokens_limit


class User(Document):
    """User document model"""

    # Basic Information
    email: EmailStr = Field(description="User email address")
    username: str = Field(min_length=3, max_length=50, description="Unique username")
    full_name: Optional[str] = Field(None, max_length=100, description="User full name")

    # Authentication
    hashed_password: str = Field(description="Bcrypt hashed password")
    is_email_verified: bool = Field(default=False, description="Email verification status")
    email_verification_token: Optional[str] = Field(None, description="Email verification token")

    # Authorization
    role: UserRole = Field(default=UserRole.USER, description="User role")
    status: UserStatus = Field(default=UserStatus.ACTIVE, description="Account status")
    permissions: List[str] = Field(default_factory=list, description="Additional permissions")

    # API Access
    api_key: Optional[str] = Field(None, description="API key for authentication")
    api_key_hash: Optional[str] = Field(None, description="Hashed API key")
    quota: APIQuota = Field(default_factory=APIQuota, description="API usage quota")

    # Metadata
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_login: Optional[datetime] = None
    login_count: int = Field(default=0)

    # Settings
    preferences: Dict[str, Any] = Field(default_factory=dict, description="User preferences")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional user metadata")

    @field_validator('email')
    @classmethod
    def validate_email(cls, v):
        return v.lower()

    @field_validator('username')
    @classmethod
    def validate_username(cls, v):
        if not v.replace('_', '').replace('-', '').isalnum():
            raise ValueError('Username can only contain letters, numbers, hyphens and underscores')
        return v.lower()

    def update_last_login(self):
        """Update last login timestamp and increment login count"""
        self.last_login = datetime.now(timezone.utc)
        self.login_count += 1
        self.updated_at = datetime.now(timezone.utc)

    def reset_quota(self):
        """Reset API quota for new period"""
        self.quota = APIQuota()
        self.updated_at = datetime.now(timezone.utc)

    def has_permission(self, permission: str) -> bool:
        """Check if user has specific permission"""
        if self.role == UserRole.ADMIN:
            return True
        return permission in self.permissions

    def is_quota_available(self) -> bool:
        """Check if user has available quota"""
        return not self.quota.is_quota_exceeded

    class Settings:
        name = "users"
        indexes = [
            IndexModel([("email", 1)], unique=True),
            IndexModel([("username", 1)], unique=True),
            IndexModel([("api_key_hash", 1)], unique=True, sparse=True),
            IndexModel([("created_at", -1)]),
            IndexModel([("status", 1), ("role", 1)]),
        ]


class RefreshToken(Document):
    """Refresh token document for JWT token rotation"""

    user_id: str = Field(description="Associated user ID")
    token_hash: str = Field(description="Hashed refresh token")
    jti: str = Field(description="JWT token ID")

    # Token lifecycle
    issued_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: datetime = Field(description="Token expiration time")
    is_revoked: bool = Field(default=False, description="Token revocation status")
    revoked_at: Optional[datetime] = None

    # Security tracking
    client_ip: Optional[str] = Field(None, description="Client IP address")
    user_agent: Optional[str] = Field(None, description="Client user agent")
    device_fingerprint: Optional[str] = Field(None, description="Device fingerprint")

    # Usage tracking
    last_used: Optional[datetime] = None
    usage_count: int = Field(default=0)

    @property
    def is_expired(self) -> bool:
        """Check if token is expired"""
        return datetime.now(timezone.utc) > self.expires_at

    @property
    def is_valid(self) -> bool:
        """Check if token is valid (not expired and not revoked)"""
        return not self.is_expired and not self.is_revoked

    def revoke(self):
        """Revoke the refresh token"""
        self.is_revoked = True
        self.revoked_at = datetime.now(timezone.utc)

    def mark_used(self):
        """Mark token as used"""
        self.last_used = datetime.now(timezone.utc)
        self.usage_count += 1

    class Settings:
        name = "refresh_tokens"
        indexes = [
            IndexModel([("token_hash", 1)], unique=True),
            IndexModel([("jti", 1)], unique=True),
            IndexModel([("user_id", 1)]),
            IndexModel([("expires_at", 1)], expireAfterSeconds=0),  # TTL index
            IndexModel([("is_revoked", 1), ("expires_at", 1)]),
        ]