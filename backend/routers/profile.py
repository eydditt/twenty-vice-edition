from fastapi import APIRouter, Depends, HTTPException, Request, Response

from backend.auth_dependencies import (
    AuthConfiguration, Authenticated, ProtectedWrite, clear_session_cookie, limit_attempt, protect_browser, require_json,
    secure_cookie,
)
from backend.auth_schemas import ChangePasswordRequest, PlayerResponse, UsernameRequest
from backend.database import DatabaseSession
from backend.game_schemas import PlayerStats
from backend.models import User
from backend.security import verify_password
from backend.services import authentication, sessions, statistics

router = APIRouter(prefix="/profile", tags=["Player profile"], dependencies=[Depends(protect_browser)])


@router.get("/stats")
def stats(auth: Authenticated, db: DatabaseSession) -> PlayerStats:
    return statistics.player_stats(db, auth.user.id)


def active_player(db: DatabaseSession, auth: ProtectedWrite) -> User:
    user = sessions.locked_session_user(db, auth.user.id, auth.session.id)
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return user


@router.patch("/username", dependencies=[Depends(require_json)])
def change_username(body: UsernameRequest, auth: ProtectedWrite, db: DatabaseSession) -> PlayerResponse:
    user = active_player(db, auth)
    user.username = body.username
    try:
        authentication.save_account(db)
    except authentication.AccountConflict:
        raise HTTPException(status_code=409, detail="Username is unavailable.") from None
    return PlayerResponse.model_validate(user)


@router.post("/change-password", status_code=204, response_class=Response, dependencies=[Depends(require_json)])
def change_password(
    body: ChangePasswordRequest, auth: ProtectedWrite, request: Request, response: Response,
    db: DatabaseSession, settings: AuthConfiguration,
) -> Response:
    limit_attempt(db, "change-password-user", str(auth.user.id), 10)
    user = active_player(db, auth)
    if not verify_password(body.current_password.get_secret_value(), user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    authentication.update_password(db, user, body.new_password.get_secret_value())
    clear_session_cookie(response, secure_cookie(request, settings))
    response.status_code = 204
    return response
