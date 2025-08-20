import hashlib
import secrets
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, Tuple
import jwt
from jwt import PyJWTError
from passlib.context import CryptContext
import structlog

from ..config.settings import settings
from ..models.user import User, RefreshToken, UserRole, UserStatus

logger = structlog.get_logger(__name__)

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class AuthService:
    """Authentication and authorization service"""

    @staticmethod
    def hash_password(password: str) -> str:
        """Hash a password using bcrypt"""
        return pwd_context.hash(password)

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """Verify a password against its hash"""
        return pwd_context.verify(plain_password, hashed_password)

    @staticmethod
    def generate_api_key() -> Tuple[str, str]:
        """Generate API key and its hash"""
        api_key = secrets.token_urlsafe(32)
        api_key_hash = hashlib.sha256(api_key.encode()).hexdigest()
        return api_key, api_key_hash

    @staticmethod
    def create_access_token(user: User, additional_claims: Optional[Dict] = None) -> str:
        """Create JWT access token"""
        now = datetime.now(timezone.utc)
        expire = now + timedelta(seconds=settings.ACCESS_TOKEN_TTL)

        payload = {
            "sub": str(user.id),  # Subject (user ID)
            "email": user.email,
            "username": user.username,
            "role": user.role,
            "permissions": user.permissions,
            "iat": now,  # Issued at
            "exp": expire,  # Expiration time
            "nbf": now,  # Not before
            "iss": settings.JWT_ISSUER,  # Issuer
            "aud": settings.JWT_AUDIENCE,  # Audience
            "jti": str(uuid.uuid4()),  # JWT ID
        }

        # Add any additional claims
        if additional_claims:
            payload.update(additional_claims)

        return jwt.encode(
            payload,
            settings.JWT_PRIVATE_KEY,
            algorithm=settings.JWT_ALGORITHM
        )

    @staticmethod
    async def create_refresh_token(
        user: User,
        client_ip: Optional[str] = None,
        user_agent: Optional[str] = None,
        device_fingerprint: Optional[str] = None
    ) -> Tuple[str, RefreshToken]:
        """Create refresh token and store in database"""
        # Generate token
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode()).hexdigest()

        # Create refresh token document
        refresh_token = RefreshToken(
            user_id=str(user.id),
            token_hash=token_hash,
            jti=str(uuid.uuid4()),
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=settings.REFRESH_TOKEN_TTL),
            client_ip=client_ip,
            user_agent=user_agent,
            device_fingerprint=device_fingerprint
        )

        await refresh_token.save()

        return token, refresh_token

    @staticmethod
    async def verify_refresh_token(token: str) -> Optional[RefreshToken]:
        """Verify refresh token and return token document"""
        try:
            token_hash = hashlib.sha256(token.encode()).hexdigest()

            refresh_token = await RefreshToken.find_one(
                RefreshToken.token_hash == token_hash,
                RefreshToken.is_revoked == False
            )

            if not refresh_token or not refresh_token.is_valid:
                return None

            # Mark as used
            refresh_token.mark_used()
            await refresh_token.save()

            return refresh_token

        except Exception as e:
            logger.error(f"Refresh token verification failed: {str(e)}")
            return None

    @staticmethod
    async def rotate_refresh_token(
        old_token: str,
        client_ip: Optional[str] = None,
        user_agent: Optional[str] = None,
        device_fingerprint: Optional[str] = None
    ) -> Optional[Tuple[str, str, RefreshToken]]:
        """Rotate refresh token - revoke old, create new"""
        try:
            # Verify old token
            old_refresh_token = await AuthService.verify_refresh_token(old_token)
            if not old_refresh_token:
                return None

            # Get user
            user = await User.get(old_refresh_token.user_id)
            if not user or user.status != UserStatus.ACTIVE:
                return None

            # Revoke old token
            old_refresh_token.revoke()
            await old_refresh_token.save()

            # Create new tokens
            access_token = AuthService.create_access_token(user)
            new_refresh_token_str, new_refresh_token = await AuthService.create_refresh_token(
                user, client_ip, user_agent, device_fingerprint
            )

            return access_token, new_refresh_token_str, new_refresh_token

        except Exception as e:
            logger.error(f"Token rotation failed: {str(e)}")
            return None

    @staticmethod
    async def revoke_user_tokens(user_id: str) -> int:
        """Revoke all refresh tokens for a user"""
        try:
            tokens = await RefreshToken.find(
                RefreshToken.user_id == user_id,
                RefreshToken.is_revoked == False
            ).to_list()

            count = 0
            for token in tokens:
                token.revoke()
                await token.save()
                count += 1

            logger.info(f"Revoked {count} tokens for user {user_id}")
            return count

        except Exception as e:
            logger.error(f"Token revocation failed: {str(e)}")
            return 0

    @staticmethod
    async def cleanup_expired_tokens() -> int:
        """Clean up expired refresh tokens"""
        try:
            expired_tokens = await RefreshToken.find(
                RefreshToken.expires_at < datetime.now(timezone.utc)
            ).to_list()

            count = 0
            for token in expired_tokens:
                await token.delete()
                count += 1

            logger.info(f"Cleaned up {count} expired tokens")
            return count

        except Exception as e:
            logger.error(f"Token cleanup failed: {str(e)}")
            return 0

    @staticmethod
    async def authenticate_user(email_or_username: str, password: str) -> Optional[User]:
        """Authenticate user with email/username and password"""
        try:
            # Find user by email or username
            user = await User.find_one({
                "$or": [
                    {"email": email_or_username.lower()},
                    {"username": email_or_username.lower()}
                ]
            })

            if not user or user.status != UserStatus.ACTIVE:
                return None

            # Verify password
            if not AuthService.verify_password(password, user.hashed_password):
                return None

            # Update login stats
            user.update_last_login()
            await user.save()

            return user

        except Exception as e:
            logger.error(f"User authentication failed: {str(e)}")
            return None

    @staticmethod
    async def create_user(
        email: str,
        username: str,
        password: str,
        full_name: Optional[str] = None,
        role: UserRole = UserRole.USER
    ) -> Optional[User]:
        """Create a new user"""
        try:
            # Check if user already exists
            existing_user = await User.find_one({
                "$or": [
                    {"email": email.lower()},
                    {"username": username.lower()}
                ]
            })

            if existing_user:
                return None

            # Hash password
            hashed_password = AuthService.hash_password(password)

            # Create user
            user = User(
                email=email.lower(),
                username=username.lower(),
                full_name=full_name,
                hashed_password=hashed_password,
                role=role,
                status=UserStatus.ACTIVE
            )

            await user.save()

            logger.info(f"Created new user: {user.email}")
            return user

        except Exception as e:
            logger.error(f"User creation failed: {str(e)}")
            return None
