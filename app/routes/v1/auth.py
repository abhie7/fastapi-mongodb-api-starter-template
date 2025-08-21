from datetime import datetime, timedelta
import jwt
from fastapi import APIRouter, HTTPException, status, Request, Depends
from pydantic import BaseModel, Field, field_validator
import logging
from passlib.context import CryptContext

from ...config.settings import settings
from ...models.user import User

logger = logging.getLogger(__name__)

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

router = APIRouter(prefix="/auth", tags=["Authentication"])


# Request/Response Models
class LoginRequest(BaseModel):
    email_or_username: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=8, max_length=100)


class RegisterRequest(BaseModel):
    email: str = Field(..., description="Valid email address")
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_-]+$")
    password: str = Field(..., min_length=8, max_length=100)
    full_name: str = Field(..., max_length=100)

    @field_validator('email')
    @classmethod
    def validate_email(cls, v):
        if '@' not in v or '.' not in v:
            raise ValueError('Invalid email format')
        return v.lower()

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
    user: dict


class MessageResponse(BaseModel):
    message: str


def create_access_token(user: User) -> tuple[str, str]:
    """Create JWT access and refresh tokens"""
    now = datetime.utcnow()

    # Access token payload
    access_payload = {
        "sub": str(user.id),
        "email": user.email,
        "username": user.username,
        "role": user.role,
        "iat": now,
        "exp": now + timedelta(seconds=settings.ACCESS_TOKEN_TTL),
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
    }

    # Refresh token payload
    refresh_payload = {
        "sub": str(user.id),
        "type": "refresh",
        "iat": now,
        "exp": now + timedelta(seconds=settings.REFRESH_TOKEN_TTL),
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
    }

    # Create tokens
    access_token = jwt.encode(access_payload, settings.JWT_PRIVATE_KEY, algorithm=settings.JWT_ALGORITHM)
    refresh_token = jwt.encode(refresh_payload, settings.JWT_PRIVATE_KEY, algorithm=settings.JWT_ALGORITHM)

    return access_token, refresh_token


@router.post("/register", response_model=TokenResponse)
async def register(request: RegisterRequest, req: Request):
    """Register a new user account with real database storage"""
    try:
        logger.info(f"Registration attempt for email: {request.email}")

        # Check if user already exists
        existing_user = await User.find_one(
            {"$or": [
                {"email": request.email},
                {"username": request.username}
            ]}
        )

        if existing_user:
            if existing_user.email == request.email:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Email already registered"
                )
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Username already taken"
                )

        # Hash password
        password_hash = pwd_context.hash(request.password)

        # Create new user
        new_user = User(
            email=request.email,
            username=request.username,
            full_name=request.full_name,
            password_hash=password_hash,
            is_active=True,
            is_verified=False,
            role="user"
        )

        # Save to database
        await new_user.create()
        logger.info(f"User created successfully: {new_user.email}")

        # Generate tokens
        access_token, refresh_token = create_access_token(new_user)

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.ACCESS_TOKEN_TTL,
            user={
                "id": str(new_user.id),
                "email": new_user.email,
                "username": new_user.username,
                "full_name": new_user.full_name,
                "role": new_user.role,
                "is_verified": new_user.is_verified
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Registration failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed. Please try again."
        )


@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest, req: Request):
    """Authenticate user and return tokens with real database verification"""
    try:
        logger.info(f"Login attempt for: {request.email_or_username}")

        # Find user by email or username
        user = await User.find_one({
            "$or": [
                {"email": request.email_or_username.lower()},
                {"username": request.email_or_username.lower()}
            ]
        })

        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials"
            )

        # Verify password
        if not pwd_context.verify(request.password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials"
            )

        # Check if user is active
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Account is deactivated"
            )

        # Update last login
        user.update_last_login()
        await user.save()

        # Generate tokens
        access_token, refresh_token = create_access_token(user)

        logger.info(f"Login successful for user: {user.email}")

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.ACCESS_TOKEN_TTL,
            user={
                "id": str(user.id),
                "email": user.email,
                "username": user.username,
                "full_name": user.full_name,
                "role": user.role,
                "is_verified": user.is_verified,
                "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Login failed. Please try again."
        )


async def get_current_user(req: Request) -> User:
    """Dependency to get current authenticated user"""
    user_data = getattr(req.state, 'user', None)
    if not user_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required"
        )

    user = await User.get(user_data['user_id'])
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user session"
        )

    return user


@router.get("/me")
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Get current user information"""
    return {
        "id": str(current_user.id),
        "email": current_user.email,
        "username": current_user.username,
        "full_name": current_user.full_name,
        "role": current_user.role,
        "is_verified": current_user.is_verified,
        "is_active": current_user.is_active,
        "created_at": current_user.created_at.isoformat(),
        "last_login_at": current_user.last_login_at.isoformat() if current_user.last_login_at else None,
        "preferences": current_user.preferences,
        "metadata": current_user.metadata
    }


@router.get("/demo-protected")
async def demo_protected_endpoint(current_user: User = Depends(get_current_user)):
    """Demo protected endpoint with real authentication"""
    return {
        "message": f"Hello {current_user.username}! This is a protected endpoint.",
        "user_info": {
            "email": current_user.email,
            "role": current_user.role,
            "is_admin": current_user.is_admin
        },
        "timestamp": datetime.utcnow().isoformat()
    }
