from datetime import UTC

from fastapi import APIRouter, Cookie, Depends, Request, Response, status
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import settings
from app.core.dependencies import AuthenticatedUser, get_current_user, get_db
from app.modules.identity.application.dtos import (
    ChangePasswordCommand,
    LoginCommand,
    RefreshTokenCommand,
    RequestPasswordResetCommand,
    ResetPasswordCommand,
    StartRegisterCommand,
    VerifyRegisterOtpCommand,
)
from app.modules.identity.application.use_cases import (
    ChangePasswordUseCase,
    LoginUseCase,
    LogoutUseCase,
    RefreshTokenUseCase,
    RequestPasswordResetUseCase,
    ResetPasswordUseCase,
    StartRegisterUseCase,
    VerifyRegisterOtpUseCase,
)
from app.modules.identity.domain.entities import User
from app.modules.identity.domain.exceptions import UserAlreadyExistsException
from app.modules.identity.domain.rules import normalize_email
from app.modules.identity.infrastructure.email_service import EmailService
from app.modules.identity.infrastructure.repositories import (
    PyMongoEmailOtpRepository,
    PyMongoRefreshSessionRepository,
    PyMongoUserRepository,
)
from app.modules.identity.presentation.requests import (
    ChangePasswordRequest,
    CheckEmailRequest,
    DirectRegisterRequest,
    ForgotPasswordRequest,
    LoginRequest,
    ResetPasswordRequest,
    StartRegisterRequest,
    VerifyRegisterOtpRequest,
    VerifyResetPasswordTokenRequest,
)
from app.modules.identity.presentation.responses import (
    AuthSuccessResponse,
    CheckEmailResponse,
    SimpleMessageResponse,
    UserDTO,
)

router = APIRouter(prefix="/auth", tags=["Identity & Authentication"])


def _set_refresh_cookie(response: Response, refresh_token: str, remember_me: bool) -> None:
    max_age = 7 * 24 * 3600 if remember_me else None
    response.set_cookie(
        key="refreshToken",
        value=refresh_token,
        httponly=True,
        samesite="lax",
        secure=(settings.ENVIRONMENT == "production"),
        path="/api/v1/auth",
        max_age=max_age,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key="refreshToken",
        path="/api/v1/auth",
        httponly=True,
        samesite="lax",
    )


@router.post("/check-email", response_model=CheckEmailResponse)
async def check_email(payload: CheckEmailRequest, db: AsyncDatabase = Depends(get_db)):
    email = normalize_email(payload.email)
    user_repo = PyMongoUserRepository(db)
    existing = await user_repo.get_by_email(email)
    if existing:
        return CheckEmailResponse(available=False, message="This email is already in use.")
    return CheckEmailResponse(available=True, message="This email is available.")


@router.post("/register/start")
async def start_register(payload: StartRegisterRequest, db: AsyncDatabase = Depends(get_db)):
    use_case = StartRegisterUseCase(
        user_repo=PyMongoUserRepository(db),
        otp_repo=PyMongoEmailOtpRepository(db),
        email_gateway=EmailService(),
    )
    cmd = StartRegisterCommand(
        full_name=payload.full_name,
        email=payload.email,
        password=payload.password,
        confirm_password=payload.confirm_password,
        role=payload.role,
        organization_id=payload.organization_id,
        remember_me=payload.remember_me,
    )
    return await use_case.execute(cmd)


@router.post(
    "/register/verify-otp", response_model=AuthSuccessResponse, status_code=status.HTTP_201_CREATED
)
async def verify_register_otp(
    payload: VerifyRegisterOtpRequest,
    response: Response,
    db: AsyncDatabase = Depends(get_db),
):
    use_case = VerifyRegisterOtpUseCase(
        user_repo=PyMongoUserRepository(db),
        otp_repo=PyMongoEmailOtpRepository(db),
        session_repo=PyMongoRefreshSessionRepository(db),
    )
    cmd = VerifyRegisterOtpCommand(
        email=payload.email,
        otp=payload.otp,
        remember_me=payload.remember_me,
    )
    tokens = await use_case.execute(cmd)
    _set_refresh_cookie(response, tokens.refresh_token, tokens.remember_me)

    return AuthSuccessResponse(
        message="Registration verified successfully.",
        accessToken=tokens.access_token,
        rememberMe=tokens.remember_me,
        user=tokens.user,
    )


@router.post("/register", response_model=AuthSuccessResponse, status_code=status.HTTP_201_CREATED)
async def direct_register(
    payload: DirectRegisterRequest,
    response: Response,
    db: AsyncDatabase = Depends(get_db),
):
    # Direct registration fallback without requiring email OTP step
    user_repo = PyMongoUserRepository(db)
    session_repo = PyMongoRefreshSessionRepository(db)

    email = normalize_email(payload.email)
    existing = await user_repo.get_by_email(email)
    if existing:
        raise UserAlreadyExistsException(email)

    import hashlib
    import uuid
    from datetime import datetime, timedelta

    from app.core.security import create_access_token, create_refresh_token, hash_password
    from app.modules.identity.domain.entities import RefreshSession

    hashed_pw = hash_password(payload.password)
    user = User(
        id="",
        email=email,
        password_hash=hashed_pw,
        full_name=payload.full_name,
        role=payload.role,
        organization_id=payload.organization_id or None,
        is_active=True,
    )
    saved_user = await user_repo.create(user)

    access_token = create_access_token(
        user_id=saved_user.id,
        email=saved_user.email,
        role=saved_user.role,
        organization_id=saved_user.organization_id,
        remember_me=payload.remember_me,
    )
    refresh_token = create_refresh_token(
        user_id=saved_user.id,
        email=saved_user.email,
        role=saved_user.role,
        remember_me=payload.remember_me,
    )

    family_id = str(uuid.uuid4())
    refresh_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()
    expires_at = datetime.now(UTC) + timedelta(days=settings.JWT_REFRESH_EXPIRES_DAYS)

    session = RefreshSession(
        id="",
        user_id=saved_user.id,
        session_family_id=family_id,
        current_token_hash=refresh_hash,
        expires_at=expires_at,
    )
    await session_repo.create(session)
    _set_refresh_cookie(response, refresh_token, payload.remember_me)

    user_dto = UserDTO(
        id=saved_user.id,
        email=saved_user.email,
        fullName=saved_user.full_name,
        role=saved_user.role,
        organization=saved_user.organization_name or "",
        organizationId=saved_user.organization_id or "",
        organizationName=saved_user.organization_name or "",
        createdAt=saved_user.created_at,
    )
    return AuthSuccessResponse(
        message="Registered successfully.",
        accessToken=access_token,
        rememberMe=payload.remember_me,
        user=user_dto,
    )


@router.post("/login", response_model=AuthSuccessResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncDatabase = Depends(get_db),
):
    use_case = LoginUseCase(
        user_repo=PyMongoUserRepository(db),
        session_repo=PyMongoRefreshSessionRepository(db),
    )
    cmd = LoginCommand(
        email=payload.email,
        password=payload.password,
        remember_me=payload.remember_me,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )
    tokens = await use_case.execute(cmd)
    _set_refresh_cookie(response, tokens.refresh_token, tokens.remember_me)

    return AuthSuccessResponse(
        message="Logged in successfully.",
        accessToken=tokens.access_token,
        rememberMe=tokens.remember_me,
        user=tokens.user,
    )


@router.post("/refresh", response_model=AuthSuccessResponse)
async def refresh_session(
    request: Request,
    response: Response,
    refreshToken: str | None = Cookie(default=None),
    db: AsyncDatabase = Depends(get_db),
):
    use_case = RefreshTokenUseCase(
        user_repo=PyMongoUserRepository(db),
        session_repo=PyMongoRefreshSessionRepository(db),
    )
    # Extract token from cookie, or Authorization header as fallback
    token = refreshToken
    if not token and request.headers.get("x-refresh-token"):
        token = request.headers.get("x-refresh-token")

    cmd = RefreshTokenCommand(
        refresh_token=token or "",
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )
    tokens = await use_case.execute(cmd)
    _set_refresh_cookie(response, tokens.refresh_token, tokens.remember_me)

    return AuthSuccessResponse(
        message="Session refreshed.",
        accessToken=tokens.access_token,
        rememberMe=tokens.remember_me,
        user=tokens.user,
    )


@router.post("/logout", response_model=SimpleMessageResponse)
async def logout(
    response: Response,
    refreshToken: str | None = Cookie(default=None),
    db: AsyncDatabase = Depends(get_db),
):
    use_case = LogoutUseCase(
        session_repo=PyMongoRefreshSessionRepository(db),
        user_repo=PyMongoUserRepository(db),
    )
    await use_case.execute(refreshToken)
    _clear_refresh_cookie(response)
    return SimpleMessageResponse(message="Logged out successfully.")


@router.post("/forgot-password", response_model=SimpleMessageResponse)
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: AsyncDatabase = Depends(get_db),
):
    use_case = RequestPasswordResetUseCase(
        user_repo=PyMongoUserRepository(db),
        email_gateway=EmailService(),
    )
    origin = request.headers.get("origin") or "http://localhost:5173"
    result = await use_case.execute(
        RequestPasswordResetCommand(email=payload.email, role=payload.role),
        origin=origin,
    )
    return SimpleMessageResponse(message=result["message"])


@router.post("/reset-password/verify", response_model=SimpleMessageResponse)
async def verify_reset_password_token(
    payload: VerifyResetPasswordTokenRequest,
    db: AsyncDatabase = Depends(get_db),
):
    import hashlib
    from datetime import datetime

    from app.modules.identity.domain.exceptions import InvalidTokenException

    token_hash = hashlib.sha256(payload.token.strip().encode("utf-8")).hexdigest()
    now = datetime.now(UTC)
    user_doc = await db["users"].find_one(
        {
            "$and": [
                {
                    "$or": [
                        {"resetPasswordTokenHash": token_hash},
                        {"reset_password_token_hash": token_hash},
                    ]
                },
                {
                    "$or": [
                        {"resetPasswordExpiresAt": {"$gt": now}},
                        {"reset_password_expires_at": {"$gt": now}},
                    ]
                },
            ]
        }
    )
    if not user_doc:
        raise InvalidTokenException("Password reset link is invalid or has expired.")

    return SimpleMessageResponse(message="Token is valid.")


@router.post("/reset-password", response_model=SimpleMessageResponse)
async def reset_password(
    payload: ResetPasswordRequest,
    db: AsyncDatabase = Depends(get_db),
):
    use_case = ResetPasswordUseCase(
        user_repo=PyMongoUserRepository(db),
        session_repo=PyMongoRefreshSessionRepository(db),
    )
    await use_case.execute(
        ResetPasswordCommand(
            token=payload.token,
            password=payload.password,
            confirm_password=payload.confirm_password,
        )
    )
    return SimpleMessageResponse(
        message="Password reset successfully. Please log in with your new password."
    )


@router.get("/me")
async def get_me(
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    user_repo = PyMongoUserRepository(db)
    user = await user_repo.get_by_id(current_user.id)
    if not user:
        from app.core.exceptions import EntityNotFoundException

        raise EntityNotFoundException("User", current_user.id)

    user_dto = UserDTO(
        id=user.id,
        email=user.email,
        fullName=user.full_name,
        role=user.role,
        organization=user.organization_name or "",
        organizationId=user.organization_id or "",
        organizationName=user.organization_name or "",
        createdAt=user.created_at,
    )
    return {"user": user_dto}


@router.post("/change-password", response_model=SimpleMessageResponse)
async def change_password(
    payload: ChangePasswordRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    use_case = ChangePasswordUseCase(
        user_repo=PyMongoUserRepository(db),
        session_repo=PyMongoRefreshSessionRepository(db),
    )
    cmd = ChangePasswordCommand(
        user_id=current_user.id,
        current_password=payload.current_password,
        new_password=payload.new_password,
        confirm_password=payload.confirm_password,
    )
    await use_case.execute(cmd)
    return SimpleMessageResponse(message="Password changed successfully.")
