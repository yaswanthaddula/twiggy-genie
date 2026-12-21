from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session
from app.auth.dependencies import get_current_user
from app.auth.security import create_access_token
from app.database import get_db
from app.models.user import User
from app.schemas.auth import (
    EmailOnlyRequest,
    LoginRequest,
    MessageResponse,
    ProfileUpdateRequest,
    RegisterRequest,
    RegisterResponse,
    ResetPasswordRequest,
    TokenResponse,
    UserProfileResponse,
    UserResponse,
    VerifyEmailRequest,
    VerifyResetOTPRequest,
)
from app.services.auth_service import (
    authenticate_user,
    register_user,
    request_password_reset,
    resend_verification_otp,
    reset_password_with_otp,
    update_user_profile,
    verify_email_otp,
    verify_reset_otp,
)
from app.services.rate_limiter import check_rate_limit

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _client_key(request: Request, action: str, email: str) -> str:
    ip = request.client.host if request.client else "unknown"
    return f"{action}:{ip}:{email.lower().strip()}"


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> RegisterResponse:
    """Register a pending unverified user and send an email verification OTP."""
    check_rate_limit(
        _client_key(request, "register", payload.email),
        max_requests=10,
        window_seconds=300,
    )
    user = register_user(db, payload)
    return RegisterResponse(
        message="Registration successful. Please check your email for the 6-digit verification code.",
        email=user.email,
        verification_required=True,
    )


@router.post("/verify-email", response_model=TokenResponse)
def verify_email(
    payload: VerifyEmailRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Verify a user's email address with a 6-digit OTP and issue a JWT."""
    check_rate_limit(
        _client_key(request, "verify-email", payload.email),
        max_requests=15,
        window_seconds=300,
    )
    user = verify_email_otp(db, email=payload.email, otp_code=payload.otp)
    token = create_access_token(
        user_id=user.id,
        email=user.email,
        token_version=user.token_version,
    )
    return TokenResponse(
        access_token=token,
        user=UserResponse.model_validate(user),
    )


@router.post("/resend-verification", response_model=MessageResponse)
def resend_verification(
    payload: EmailOnlyRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Resend an email verification OTP with cooldown and generic response."""
    check_rate_limit(
        _client_key(request, "resend-verification", payload.email),
        max_requests=10,
        window_seconds=300,
    )
    resend_verification_otp(db, email=payload.email)
    return MessageResponse(
        message="If your account is pending verification, a new verification code has been sent."
    )


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(
    payload: EmailOnlyRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Request a password-reset OTP with generic response."""
    check_rate_limit(
        _client_key(request, "forgot-password", payload.email),
        max_requests=10,
        window_seconds=300,
    )
    request_password_reset(db, email=payload.email)
    return MessageResponse(
        message="If an account with that email exists, a password reset code has been sent."
    )


@router.post("/verify-reset-otp", response_model=MessageResponse)
def verify_password_reset_otp(
    payload: VerifyResetOTPRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Validate a password-reset OTP before submitting the new password."""
    check_rate_limit(
        _client_key(request, "verify-reset-otp", payload.email),
        max_requests=15,
        window_seconds=300,
    )
    verify_reset_otp(db, email=payload.email, otp_code=payload.otp)
    return MessageResponse(message="Reset code verified.")


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Reset password using a valid OTP and invalidate existing JWT sessions."""
    check_rate_limit(
        _client_key(request, "reset-password", payload.email),
        max_requests=10,
        window_seconds=300,
    )
    reset_password_with_otp(
        db,
        email=payload.email,
        otp_code=payload.otp,
        new_password=payload.new_password,
    )
    return MessageResponse(
        message="Password has been reset successfully. Please sign in with your new password."
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Validate user credentials and return a JWT access token."""
    user = authenticate_user(db, payload.email, payload.password)
    token = create_access_token(
        user_id=user.id,
        email=user.email,
        token_version=user.token_version,
    )
    return TokenResponse(
        access_token=token,
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse)
def read_current_user(
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    """Return the authenticated user's account and profile."""
    return UserResponse.model_validate(current_user)


@router.put("/profile", response_model=UserProfileResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    """Update the authenticated user's profile and dietary preferences."""
    profile = update_user_profile(db, current_user, payload)
    return UserProfileResponse.model_validate(profile)
