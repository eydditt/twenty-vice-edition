from dataclasses import dataclass, field
import hmac
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response

from backend.auth_config import LOOPBACK, AuthSettings
from backend.database import DatabaseSession
from backend.models import LoginSession, User
from backend.security import csrf_token
from backend.services.rate_limit import WINDOW_SECONDS, allow_attempt
from backend.services.sessions import SESSION_COOKIE, SESSION_DURATION, lookup_session

CSRF_HEADER = "X-CSRF-Token"


@dataclass(frozen=True)
class Authentication:
    session: LoginSession
    user: User
    token: str = field(repr=False)


def auth_settings(request: Request) -> AuthSettings:
    return request.app.state.auth_settings


AuthConfiguration = Annotated[AuthSettings, Depends(auth_settings)]


def protect_browser(request: Request, settings: AuthConfiguration) -> None:
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    origin = request.headers.get("origin")
    allowed = {f"{request.url.scheme}://{request.url.netloc}", settings.frontend_url}
    if (origin is not None and origin not in allowed) or request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(status_code=403, detail="Request origin is not allowed.")


def require_json(request: Request) -> None:
    media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        raise HTTPException(status_code=415, detail="Use application/json.")


def require_authentication(request: Request, db: DatabaseSession) -> Authentication:
    token = request.cookies.get(SESSION_COOKIE)
    found = lookup_session(db, token)
    if found is None or token is None:
        raise HTTPException(status_code=401, detail="Authentication required.")
    session, user = found
    return Authentication(session, user, token)


Authenticated = Annotated[Authentication, Depends(require_authentication)]


def require_csrf(request: Request, auth: Authenticated) -> Authentication:
    supplied = request.headers.get(CSRF_HEADER, "")
    if not supplied.isascii() or not hmac.compare_digest(supplied, csrf_token(auth.token)):
        raise HTTPException(status_code=403, detail="Invalid CSRF token.")
    return auth


ProtectedWrite = Annotated[Authentication, Depends(require_csrf)]


def set_session_cookie(response: Response, token: str, secure: bool) -> None:
    response.set_cookie(
        SESSION_COOKIE, token, max_age=int(SESSION_DURATION.total_seconds()),
        httponly=True, secure=secure, samesite="lax", path="/",
    )
    response.headers[CSRF_HEADER] = csrf_token(token)


def clear_session_cookie(response: Response, secure: bool) -> None:
    response.delete_cookie(SESSION_COOKIE, httponly=True, secure=secure, samesite="lax", path="/")


def secure_cookie(request: Request, settings: AuthSettings) -> bool:
    return settings.secure_cookies or request.url.scheme == "https" or request.url.hostname not in LOOPBACK


def limit_attempt(db: DatabaseSession, scope: str, key: str, limit: int) -> None:
    if not allow_attempt(db, scope, key, limit):
        raise HTTPException(
            status_code=429, detail="Too many requests. Try again later.",
            headers={"Retry-After": str(WINDOW_SECONDS)},
        )


def client_address(request: Request) -> str:
    return request.client.host if request.client else "unknown"
