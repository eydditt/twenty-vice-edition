from datetime import UTC, datetime, timedelta
import re
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.models import LoginSession, User
from backend.security import digest_token, new_token
from backend.transactions import begin_write, database_now

SESSION_COOKIE = "twenty_session"
SESSION_DURATION = timedelta(days=7)
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")


def create_session(db: Session, user_id: UUID) -> str:
    token = new_token()
    db.add(LoginSession(
        user_id=user_id,
        token_digest=digest_token(token),
        expires_at=datetime.now(UTC) + SESSION_DURATION,
    ))
    return token


def lookup_session(db: Session, token: str | None) -> tuple[LoginSession, User] | None:
    if token is None or TOKEN_PATTERN.fullmatch(token) is None:
        return None
    row = db.execute(
        select(LoginSession, User)
        .join(User, User.id == LoginSession.user_id)
        .where(LoginSession.token_digest == digest_token(token), LoginSession.expires_at > database_now(db))
    ).one_or_none()
    return (row[0], row[1]) if row is not None else None


def locked_session_user(db: Session, user_id: UUID, session_id: UUID) -> User | None:
    begin_write(db)
    user = db.scalar(select(User).where(User.id == user_id).with_for_update().execution_options(populate_existing=True))
    active = db.scalar(select(LoginSession.id).where(
        LoginSession.id == session_id, LoginSession.user_id == user_id,
        LoginSession.expires_at > database_now(db),
    ).with_for_update())
    return user if active is not None else None


def revoke_session(db: Session, session_id: UUID) -> None:
    db.execute(delete(LoginSession).where(LoginSession.id == session_id))


def revoke_user_sessions(db: Session, user_id: UUID) -> None:
    db.execute(delete(LoginSession).where(LoginSession.user_id == user_id))
