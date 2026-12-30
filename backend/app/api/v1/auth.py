from typing import Annotated

from authlib.integrations.base_client import OAuthError
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from httpx import HTTPError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserResponse,
    VerifyEmailRequest,
)
from app.schemas.common import ErrorEnvelope
from app.services import auth_service, oauth_service

router = APIRouter(prefix="/auth", tags=["auth"])
settings = get_settings()

REFRESH_COOKIE_NAME = settings.REFRESH_COOKIE_NAME
REFRESH_COOKIE_PATH = "/api/v1/auth"


def _set_refresh_cookie(response: Response, raw_token: str) -> None:
    max_age = int(getattr(settings, "REFRESH_TOKEN_EXPIRE_DAYS", 7)) * 24 * 60 * 60
    secure = bool(getattr(settings, "COOKIE_SECURE", False))
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=secure,
        samesite=settings.COOKIE_SAMESITE,
        domain=settings.COOKIE_DOMAIN or None,
        path=REFRESH_COOKIE_PATH,
        max_age=max_age,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        secure=settings.COOKIE_SECURE,
        httponly=True,
        key=REFRESH_COOKIE_NAME,
        path=REFRESH_COOKIE_PATH,
        samesite=settings.COOKIE_SAMESITE,
        domain=settings.COOKIE_DOMAIN or None,
    )


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    request: Request,
    background: BackgroundTasks,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    user = await auth_service.register_user(
        db,
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
    )
    background.add_task(auth_service.send_account_email, request.app.state.session_factory, user.email, "verify", user.id)
    return user


@router.post("/login", response_model=TokenResponse, responses={401: {"model": ErrorEnvelope}})
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    access_token, raw_refresh = await auth_service.login_user(
        db,
        email=payload.email,
        password=payload.password,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )
    _set_refresh_cookie(response, raw_refresh)
    return TokenResponse(access_token=access_token)


def _check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    trusted = {*request.app.state.settings.ALLOWED_CORS_ORIGINS, str(request.base_url).rstrip("/")}
    if (origin and origin not in trusted) or (not origin and request.headers.get("sec-fetch-site") == "cross-site"):
        raise HTTPException(status_code=403, detail="Untrusted origin.")


@router.post("/refresh", response_model=TokenResponse, dependencies=[Depends(_check_origin)])
async def refresh(
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    if not raw_refresh:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing refresh token cookie.",
        )

    access_token, new_raw_refresh = await auth_service.rotate_refresh_token(
        db,
        raw_refresh_token=raw_refresh,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )
    _set_refresh_cookie(response, new_raw_refresh)
    return TokenResponse(access_token=access_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(_check_origin)])
async def logout(
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    if raw_refresh:
        await auth_service.revoke_refresh_token(db, raw_refresh_token=raw_refresh)
    _clear_refresh_cookie(response)


@router.get("/me", response_model=UserResponse)
async def me(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    return current_user


@router.get("/google/login")
async def google_login(request: Request) -> RedirectResponse:
    """Redirect the user to Google's authorization page."""

    oauth = request.app.state.oauth
    active_settings = request.app.state.settings

    response = await oauth.google.authorize_redirect(
        request,
        active_settings.GOOGLE_REDIRECT_URI,
    )

    return response


@router.get("/google/callback")
async def google_callback(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> RedirectResponse:
    """Validate Google's identity and establish a local session."""

    oauth = request.app.state.oauth
    active_settings = request.app.state.settings

    try:
        token = await oauth.google.authorize_access_token(request)

    except OAuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google authentication failed.",
        ) from exc

    except HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to communicate with Google.",
        ) from exc

    userinfo = token.get("userinfo")

    if not token.get("id_token") or userinfo is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google identity could not be verified.",
        )

    _, raw_refresh = await oauth_service.login_with_google(
        db,
        claims=dict(userinfo),
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )

    response = RedirectResponse(
        url=active_settings.GOOGLE_LOGIN_SUCCESS_URL,
        status_code=status.HTTP_303_SEE_OTHER,
        headers={
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
        },
    )

    _set_refresh_cookie(response, raw_refresh)

    return response


@router.post("/verify-email", status_code=204)
async def verify_email(payload: VerifyEmailRequest, db: Annotated[AsyncSession, Depends(get_db)]) -> None:
    await auth_service.verify_email(db, payload.token)


@router.post("/resend-verification", status_code=202)
async def resend_verification(request: Request, background: BackgroundTasks, user: Annotated[User, Depends(get_current_user)]) -> dict[str, str]:
    background.add_task(auth_service.send_account_email, request.app.state.session_factory, user.email, "verify", user.id)
    return {"message": "If needed, a verification email will be sent."}


@router.post("/forgot-password", status_code=202)
async def forgot_password(payload: ForgotPasswordRequest, request: Request, background: BackgroundTasks) -> dict[str, str]:
    background.add_task(auth_service.forgot_password, request.app.state.session_factory, payload.email)
    return {"message": "If eligible, you will receive a password reset link."}


@router.post("/reset-password", status_code=204)
async def reset_password(payload: ResetPasswordRequest, db: Annotated[AsyncSession, Depends(get_db)]) -> None:
    await auth_service.reset_password(db, payload.token, payload.new_password)


@router.post("/change-password", status_code=204)
async def change_password(payload: ChangePasswordRequest, response: Response, user: Annotated[User, Depends(get_current_user)], db: Annotated[AsyncSession, Depends(get_db)]) -> None:
    await auth_service.change_password(db, user.id, payload.current_password, payload.new_password)
    _clear_refresh_cookie(response)


@router.post("/logout-all", status_code=204)
async def logout_all(response: Response, user: Annotated[User, Depends(get_current_user)], db: Annotated[AsyncSession, Depends(get_db)]) -> None:
    await auth_service.logout_all(db, user.id)
    _clear_refresh_cookie(response)
