from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response

from backend.auth_dependencies import (
    AuthConfiguration, Authenticated, CSRF_HEADER, ProtectedWrite, clear_session_cookie,
    client_address, limit_attempt, protect_browser, require_json, secure_cookie, set_session_cookie,
)
from backend.auth_schemas import EmailRequest, LoginRequest, MessageResponse, PlayerResponse, RegisterRequest, ResetPasswordRequest
from backend.database import DatabaseSession
from backend.security import csrf_token
from backend.services import authentication, email, sessions
from backend.services.rate_limit import allow_attempt

router = APIRouter(prefix="/auth", tags=["Authentication"], dependencies=[Depends(protect_browser)])
FORGOT_MESSAGE = "If the account exists, a password reset email will be sent."


@router.post("/register", status_code=201, dependencies=[Depends(require_json)])
def register(body: RegisterRequest, request: Request, db: DatabaseSession) -> PlayerResponse:
    limit_attempt(db, "register-ip", client_address(request), 15)
    try:
        user = authentication.register(db, body.email, body.username, body.password.get_secret_value())
    except authentication.AccountConflict:
        raise HTTPException(status_code=409, detail="Email or username is unavailable.") from None
    return PlayerResponse.model_validate(user)


@router.post("/login", dependencies=[Depends(require_json)])
def login(
    body: LoginRequest, request: Request, response: Response, db: DatabaseSession, settings: AuthConfiguration,
) -> PlayerResponse:
    limit_attempt(db, "login-ip", client_address(request), 30)
    limit_attempt(db, "login-email", body.email.casefold(), 8)
    result = authentication.login(db, body.email, body.password.get_secret_value())
    if result is None:
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    user, token = result
    set_session_cookie(response, token, secure_cookie(request, settings))
    return PlayerResponse.model_validate(user)


@router.post("/logout", status_code=204, response_class=Response)
def logout(
    auth: ProtectedWrite, request: Request, response: Response, db: DatabaseSession, settings: AuthConfiguration,
) -> Response:
    sessions.revoke_session(db, auth.session.id)
    db.commit()
    clear_session_cookie(response, secure_cookie(request, settings))
    response.status_code = 204
    return response


@router.get("/me")
def me(auth: Authenticated, response: Response) -> PlayerResponse:
    response.headers[CSRF_HEADER] = csrf_token(auth.token)
    return PlayerResponse.model_validate(auth.user)


@router.post("/forgot-password", status_code=202, dependencies=[Depends(require_json)])
def forgot_password(
    body: EmailRequest, request: Request, background: BackgroundTasks, db: DatabaseSession,
    settings: AuthConfiguration,
) -> MessageResponse:
    limit_attempt(db, "forgot-ip", client_address(request), 15)
    allowed = allow_attempt(db, "forgot-email", body.email.casefold(), 3)
    if allowed and settings.mail and settings.frontend_url:
        background.add_task(
            email.deliver_password_reset, request.app.state.session_factory, settings.mail,
            settings.frontend_url, body.email,
        )
    return MessageResponse(message=FORGOT_MESSAGE)


@router.post("/reset-password", status_code=204, response_class=Response, dependencies=[Depends(require_json)])
def reset_password(body: ResetPasswordRequest, request: Request, db: DatabaseSession) -> Response:
    limit_attempt(db, "reset-ip", client_address(request), 15)
    if not authentication.reset_password(db, body.token.get_secret_value(), body.new_password.get_secret_value()):
        raise HTTPException(status_code=400, detail="Reset token is invalid or expired.")
    return Response(status_code=204)
