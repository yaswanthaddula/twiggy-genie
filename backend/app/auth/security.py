from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from uuid import uuid4
import bcrypt
import jwt
from fastapi import HTTPException, status
from app.config import get_settings


def hash_password(password: str) -> str:
    """Hash a plain-text password with bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), hashed_password.encode("utf-8")
        )
    except ValueError:
        return False


def generate_otp_code() -> str:
    """Generate a cryptographically secure 6-digit numeric OTP."""
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(otp: str) -> str:
    """Hash a 6-digit OTP using a random salt and HMAC-SHA256."""
    settings = get_settings()
    salt = secrets.token_hex(16)
    digest = hmac.new(
        settings.jwt_secret_key.encode("utf-8"),
        f"{salt}:{otp}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{salt}${digest}"


def verify_otp_hash(otp: str, stored_hash: str) -> bool:
    """Constant-time verification of a 6-digit OTP against its stored hash."""
    if "$" not in stored_hash:
        return False
    salt, expected_digest = stored_hash.split("$", 1)
    settings = get_settings()
    actual_digest = hmac.new(
        settings.jwt_secret_key.encode("utf-8"),
        f"{salt}:{otp}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(actual_digest, expected_digest)


def create_access_token(
    user_id: int,
    email: str,
    token_version: int = 0,
    expires_delta: timedelta | None = None,
) -> str:
    """Generate a signed JWT access token for the given user."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.jwt_expire_minutes)
    )
    payload = {
        "sub": str(user_id),
        "email": email,
        "ver": token_version,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "jti": uuid4().hex,
    }
    return jwt.encode(
        payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
    )


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        if "sub" not in payload:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return payload
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
