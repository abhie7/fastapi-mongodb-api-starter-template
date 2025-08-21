from datetime import datetime, timezone
from typing import Optional, Any
from pydantic import Field, field_validator
from beanie import Document


class User(Document):
    """Optimized User model with all data stored in database"""

    # Core user information
    email: str = Field(description="User email address")
    username: str = Field(min_length=3, max_length=50, description="Unique username")
    full_name: str = Field(max_length=100, description="User full name")
    password_hash: str = Field(description="Hashed password")

    # User status and role
    is_active: bool = Field(default=True, description="User account status")
    is_verified: bool = Field(default=False, description="Email verification status")
    role: str = Field(default="user", description="User role: user, admin, moderator")

    # API access
    api_key_hash: Optional[str] = Field(default=None, description="Hashed API key")

    # Timestamps
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_login_at: Optional[datetime] = Field(default=None, description="Last successful login")
    email_verified_at: Optional[datetime] = Field(default=None, description="Email verification timestamp")

    # User preferences stored in database
    preferences: dict = Field(default_factory=dict, description="User preferences")
    metadata: dict = Field(default_factory=dict, description="Additional user metadata")

    class Settings:
        name = "users"

    @field_validator('email')
    @classmethod
    def validate_email_lowercase(cls, v: str) -> str:
        """Ensure email is lowercase and valid"""
        if '@' not in v:
            raise ValueError('Invalid email format')
        return v.lower()

    @field_validator('username')
    @classmethod
    def validate_username(cls, v: str) -> str:
        """Ensure username meets requirements"""
        if not v.replace('_', '').replace('-', '').isalnum():
            raise ValueError('Username can only contain letters, numbers, underscores, and hyphens')
        return v.lower()

    @field_validator('role')
    @classmethod
    def validate_role(cls, v: str) -> str:
        """Validate user role"""
        allowed_roles = {'user', 'moderator', 'admin'}
        if v not in allowed_roles:
            raise ValueError(f'Role must be one of: {", ".join(allowed_roles)}')
        return v

    def update_last_login(self) -> None:
        """Update last login timestamp"""
        self.last_login_at = datetime.now(timezone.utc)
        self.updated_at = datetime.now(timezone.utc)

    def mark_email_verified(self) -> None:
        """Mark email as verified"""
        self.is_verified = True
        self.email_verified_at = datetime.now(timezone.utc)
        self.updated_at = datetime.now(timezone.utc)

    def deactivate(self) -> None:
        """Deactivate user account"""
        self.is_active = False
        self.updated_at = datetime.now(timezone.utc)

    def activate(self) -> None:
        """Activate user account"""
        self.is_active = True
        self.updated_at = datetime.now(timezone.utc)

    def set_preference(self, key: str, value: Any) -> None:
        """Set user preference"""
        self.preferences[key] = value
        self.updated_at = datetime.now(timezone.utc)

    def get_preference(self, key: str, default: Any = None) -> Any:
        """Get user preference"""
        return self.preferences.get(key, default)

    def set_metadata(self, key: str, value: Any) -> None:
        """Set user metadata"""
        self.metadata[key] = value
        self.updated_at = datetime.now(timezone.utc)

    def get_metadata(self, key: str, default: Any = None) -> Any:
        """Get user metadata"""
        return self.metadata.get(key, default)

    @property
    def is_admin(self) -> bool:
        """Check if user is admin"""
        return self.role == 'admin'

    @property
    def is_moderator(self) -> bool:
        """Check if user is moderator or admin"""
        return self.role in {'moderator', 'admin'}

    def __str__(self) -> str:
        return f"User(email={self.email}, username={self.username}, role={self.role})"

    def __repr__(self) -> str:
        return self.__str__()