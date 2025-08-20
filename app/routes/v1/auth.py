from datetime import datetime
from typing import Optional
from fastapi import APIRouter, HTTPException, status, Request
from pydantic import BaseModel, EmailStr, Field, field_validator
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])


# Request/Response Models
class LoginRequest(BaseModel):
    email_or_username: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=8, max_length=100)


class RegisterRequest(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")
    password: str = Field(..., min_length=8, max_length=100)
    full_name: Optional[str] = Field(None, max_length=100)

    @field_validator('password')
    @classmethod
    def validate_password(cls, v):
        if not any(c.isupper() for c in v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not any(c.islower() for c in v):
            raise ValueError('Password must contain at least one lowercase letter')
        if not any(c.isdigit() for c in v):
            raise ValueError('Password must contain at least one digit')
        if not any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in v):
            raise ValueError('Password must contain at least one special character')
        return v


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user_id: str
    email: str
    username: str
    role: str


class MessageResponse(BaseModel):
    message: str


@router.post("/register", response_model=TokenResponse)
async def register(request: RegisterRequest, req: Request):
    """Register a new user account (Demo endpoint)"""
    try:
        logger.info(f"Registration attempt for email: {request.email}")

        # For now, just return a mock response
        # In production, this would create the user in the database
        return TokenResponse(
            access_token="demo_access_token_here",
            refresh_token="demo_refresh_token_here",
            expires_in=900,
            user_id="demo_user_id",
            email=request.email,
            username=request.username,
            role="user"
        )

    except Exception as e:
        logger.error(f"Registration failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed"
        )


@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest, req: Request):
    """Authenticate user and return tokens (Demo endpoint)"""
    try:
        logger.info(f"Login attempt for: {request.email_or_username}")

        # For demo purposes - accept any login
        # In production, this would verify against the database
        return TokenResponse(
            access_token="demo_access_token_here",
            refresh_token="demo_refresh_token_here",
            expires_in=900,
            user_id="demo_user_id",
            email="demo@example.com",
            username=request.email_or_username,
            role="user"
        )

    except Exception as e:
        logger.error(f"Login failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Login failed"
        )


@router.get("/demo-protected")
async def demo_protected_endpoint(req: Request):
    """Demo protected endpoint"""
    return {
        "message": "This is a protected endpoint",
        "request_id": getattr(req.state, 'request_id', 'unknown'),
        "note": "In production, this would require authentication"
    }
