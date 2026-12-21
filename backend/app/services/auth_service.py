from datetime import datetime, timedelta, timezone
from uuid import uuid4
from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload
from app.auth.security import (
    create_access_token,
    generate_otp_code,
    hash_otp,
    hash_password,
    verify_otp_hash,
    verify_password,
)
from app.config import get_settings
from app.models.user import EmailOTP, User, UserProfile
from app.schemas.auth import (
    EvalTokenRequest,
    ProfileUpdateRequest,
    RegisterRequest,
)
from app.services.email_service import (
    EmailDeliveryError,
    build_otp_email_content,
    send_email,
)

MAX_OTP_ATTEMPTS = 5


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _issue_and_send_otp(
    db: Session,
    *,
    user: User,
    purpose: str,
    recipient_name: str,
    enforce_cooldown: bool = False,
) -> None:
    """Create a hashed 6-digit OTP, invalidate prior unused OTPs, and send email."""
    settings = get_settings()
    expiry_minutes = settings.otp_expiry_minutes
    cooldown_seconds = settings.otp_resend_cooldown_seconds
    now = datetime.now(timezone.utc)

    if enforce_cooldown:
        latest_otp = db.scalar(
            select(EmailOTP)
            .where(EmailOTP.user_id == user.id, EmailOTP.purpose == purpose)
            .order_by(EmailOTP.created_at.desc(), EmailOTP.id.desc())
        )
        if latest_otp is not None:
            elapsed = (now - _as_utc(latest_otp.created_at)).total_seconds()
            if elapsed < cooldown_seconds:
                remaining = int(cooldown_seconds - elapsed) + 1
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Please wait {remaining} seconds before requesting another code.",
                )

    # Invalidate any previous unused OTPs for this user and purpose
    db.execute(
        update(EmailOTP)
        .where(
            EmailOTP.user_id == user.id,
            EmailOTP.purpose == purpose,
            EmailOTP.is_used.is_(False),
        )
        .values(is_used=True, used_at=now)
    )

    otp_code = generate_otp_code()
    otp_record = EmailOTP(
        user_id=user.id,
        purpose=purpose,
        hashed_otp=hash_otp(otp_code),
        expires_at=now + timedelta(minutes=expiry_minutes),
        attempts=0,
        is_used=False,
    )
    db.add(otp_record)
    db.flush()

    subject, text_body, html_body = build_otp_email_content(
        purpose=purpose,
        otp_code=otp_code,
        recipient_name=recipient_name,
        expiry_minutes=expiry_minutes,
    )
    try:
        send_email(
            to_email=user.email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
        )
    except EmailDeliveryError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


def _verify_otp_record(
    db: Session,
    *,
    user_id: int,
    purpose: str,
    otp_code: str,
    consume: bool,
) -> EmailOTP:
    """Validate an OTP against expiry, attempt limit, and single-use rules."""
    now = datetime.now(timezone.utc)
    otp_record = db.scalar(
        select(EmailOTP)
        .where(
            EmailOTP.user_id == user_id,
            EmailOTP.purpose == purpose,
            EmailOTP.is_used.is_(False),
        )
        .order_by(EmailOTP.created_at.desc(), EmailOTP.id.desc())
    )

    if otp_record is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification code.",
        )

    if _as_utc(otp_record.expires_at) <= now:
        otp_record.is_used = True
        otp_record.used_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification code has expired. Please request a new one.",
        )

    if otp_record.attempts >= MAX_OTP_ATTEMPTS:
        otp_record.is_used = True
        otp_record.used_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum verification attempts exceeded. Please request a new code.",
        )

    if not verify_otp_hash(otp_code, otp_record.hashed_otp):
        otp_record.attempts += 1
        if otp_record.attempts >= MAX_OTP_ATTEMPTS:
            otp_record.is_used = True
            otp_record.used_at = now
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Maximum verification attempts exceeded. Please request a new code.",
            )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification code.",
        )

    if consume:
        otp_record.is_used = True
        otp_record.used_at = now

    return otp_record


def register_user(db: Session, payload: RegisterRequest) -> User:
    """Create a pending unverified user + profile and email a 6-digit OTP."""
    normalized_email = payload.email.lower().strip()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalized_email,
        hashed_password=hash_password(payload.password),
        is_active=True,
        is_verified=False,
        is_eval=False,
        token_version=0,
    )
    profile = UserProfile(
        user=user,
        full_name=payload.full_name,
        phone=payload.phone,
        address=payload.address,
        city=payload.city,
        diet_preference=payload.diet_preference,
        allergens=payload.allergens,
        default_budget=payload.default_budget,
    )
    db.add(user)
    db.add(profile)

    try:
        db.flush()
        _issue_and_send_otp(
            db,
            user=user,
            purpose="email_verification",
            recipient_name=payload.full_name,
            enforce_cooldown=False,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    return db.scalar(
        select(User).options(joinedload(User.profile)).where(User.id == user.id)
    )


def verify_email_otp(db: Session, *, email: str, otp_code: str) -> User:
    """Verify email OTP, mark the user's email as verified, and return the user."""
    normalized_email = email.lower().strip()
    user = db.scalar(
        select(User)
        .options(joinedload(User.profile))
        .where(User.email == normalized_email)
    )
    if user is None or user.is_eval:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification code.",
        )

    if user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already verified. Please sign in.",
        )

    _verify_otp_record(
        db,
        user_id=user.id,
        purpose="email_verification",
        otp_code=otp_code,
        consume=True,
    )
    user.is_verified = True
    db.commit()
    db.refresh(user)
    return user


def resend_verification_otp(db: Session, *, email: str) -> None:
    """Resend email verification OTP with cooldown, using generic behavior if unknown."""
    normalized_email = email.lower().strip()
    user = db.scalar(
        select(User)
        .options(joinedload(User.profile))
        .where(User.email == normalized_email)
    )
    if user is None or user.is_eval or user.is_verified:
        return

    recipient_name = user.profile.full_name if user.profile else ""
    try:
        _issue_and_send_otp(
            db,
            user=user,
            purpose="email_verification",
            recipient_name=recipient_name,
            enforce_cooldown=True,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise


def request_password_reset(db: Session, *, email: str) -> None:
    """Generate and send a password-reset OTP without leaking account existence."""
    normalized_email = email.lower().strip()
    user = db.scalar(
        select(User)
        .options(joinedload(User.profile))
        .where(User.email == normalized_email)
    )
    if user is None or user.is_eval:
        return

    recipient_name = user.profile.full_name if user.profile else ""
    try:
        _issue_and_send_otp(
            db,
            user=user,
            purpose="password_reset",
            recipient_name=recipient_name,
            enforce_cooldown=True,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise


def verify_reset_otp(db: Session, *, email: str, otp_code: str) -> None:
    """Check whether a password-reset OTP is currently valid without consuming it."""
    normalized_email = email.lower().strip()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or user.is_eval:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification code.",
        )

    _verify_otp_record(
        db,
        user_id=user.id,
        purpose="password_reset",
        otp_code=otp_code,
        consume=False,
    )


def reset_password_with_otp(
    db: Session, *, email: str, otp_code: str, new_password: str
) -> None:
    """Reset user password, consume OTP, and invalidate all existing JWT sessions."""
    normalized_email = email.lower().strip()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or user.is_eval:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification code.",
        )

    _verify_otp_record(
        db,
        user_id=user.id,
        purpose="password_reset",
        otp_code=otp_code,
        consume=True,
    )
    user.hashed_password = hash_password(new_password)
    user.token_version += 1
    # Password reset must NOT automatically verify an unverified account.
    db.commit()


def authenticate_user(db: Session, email: str, password: str) -> User:
    """Verify email, password, active status, and email verification."""
    normalized_email = email.lower().strip()
    user = db.scalar(
        select(User)
        .options(joinedload(User.profile))
        .where(User.email == normalized_email)
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No account found with this email. Please sign up or create an account first.",
        )
    if not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive.",
        )
    if not user.is_eval and not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email not verified. Please verify your email before logging in.",
        )
    return user


def update_user_profile(
    db: Session, user: User, payload: ProfileUpdateRequest
) -> UserProfile:
    """Update only the authenticated user's profile."""
    profile = user.profile
    if profile is None:
        profile = UserProfile(user_id=user.id)
        db.add(profile)

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(profile, field, value)

    db.commit()
    db.refresh(profile)
    return profile


def create_eval_user_and_token(db: Session, payload: EvalTokenRequest) -> str:
    """Create a fresh evaluation user + profile and return a valid JWT token."""
    unique_email = f"eval-{uuid4().hex}@eval.twiggygenie.com"
    random_secret = uuid4().hex + uuid4().hex

    user = User(
        email=unique_email,
        hashed_password=hash_password(random_secret),
        is_active=True,
        is_verified=True,
        is_eval=True,
        token_version=0,
    )
    profile = UserProfile(
        user=user,
        full_name="Evaluation User",
        city=payload.city,
        diet_preference=payload.diet,
        allergens=payload.allergens,
        default_budget=payload.budget,
    )
    db.add(user)
    db.add(profile)
    db.commit()
    db.refresh(user)

    return create_access_token(
        user_id=user.id, email=user.email, token_version=user.token_version
    )
