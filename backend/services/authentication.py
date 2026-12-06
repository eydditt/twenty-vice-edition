from datetime import UTC, datetime, timedelta
from sqlite3 import SQLITE_CONSTRAINT_UNIQUE
from uuid import UUID

from sqlalchemy import String, cast, func, literal, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.models import PasswordReset, User
from backend.security import digest_token, hash_password, new_token, verify_password
from backend.services.sessions import TOKEN_PATTERN, create_session, revoke_user_sessions
from backend.transactions import begin_write, database_now, is_sqlite

RESET_DURATION = timedelta(minutes=30)
ACCOUNT_INDEXES = {"uq_users_email_ci", "uq_users_username_ci"}
SQLITE_ACCOUNT_CONFLICTS = {
    "UNIQUE constraint failed: index 'uq_users_sqlite_email_ci'",
    "UNIQUE constraint failed: users.username",
}


class AccountConflict(Exception):
    pass


def save_account(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        diagnostic = getattr(error.orig, "diag", None)
        sqlite_conflict = (
            getattr(error.orig, "sqlite_errorcode", None) == SQLITE_CONSTRAINT_UNIQUE
            and str(error.orig) in SQLITE_ACCOUNT_CONFLICTS
        )
        if sqlite_conflict or getattr(diagnostic, "constraint_name", None) in ACCOUNT_INDEXES:
            raise AccountConflict from None
        raise


def register(db: Session, email: str, username: str, password: str) -> User:
    user = User(email=email, username=username, password_hash=hash_password(password))
    db.add(user)
    save_account(db)
    return user


def user_by_email_for_update(db: Session, email: str) -> User | None:
    begin_write(db)
    if is_sqlite(db):
        query = select(User).where(func.casefold(User.email) == email.casefold())
    else:
        folded = func.casefold(cast(literal(email), String).collate("pg_unicode_fast"))
        query = select(User).where(func.casefold(User.email.collate("pg_unicode_fast")) == folded)
    return db.scalar(query.with_for_update())


def login(db: Session, email: str, password: str) -> tuple[User, str] | None:
    user = user_by_email_for_update(db, email)
    if not verify_password(password, user.password_hash if user else None) or user is None:
        return None
    token = create_session(db, user.id)
    db.commit()
    return user, token


def invalidate_resets(db: Session, user_id: UUID) -> None:
    db.execute(update(PasswordReset).where(
        PasswordReset.user_id == user_id, PasswordReset.used_at.is_(None)
    ).values(used_at=database_now(db)))


def issue_reset(db: Session, email: str) -> tuple[str, str] | None:
    user = user_by_email_for_update(db, email)
    if user is None:
        return None
    invalidate_resets(db, user.id)
    token = new_token()
    db.add(PasswordReset(
        user_id=user.id,
        token_digest=digest_token(token),
        expires_at=datetime.now(UTC) + RESET_DURATION,
    ))
    db.commit()
    return user.email, token


def reset_password(db: Session, token: str, password: str) -> bool:
    if TOKEN_PATTERN.fullmatch(token) is None:
        return False
    begin_write(db)
    digest = digest_token(token)
    user_id = db.scalar(select(PasswordReset.user_id).where(
        PasswordReset.token_digest == digest, PasswordReset.used_at.is_(None),
        PasswordReset.expires_at > database_now(db),
    ))
    if user_id is None:
        return False
    user = db.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        return False
    now = database_now(db)
    consumed = db.scalar(update(PasswordReset).where(
        PasswordReset.token_digest == digest,
        PasswordReset.used_at.is_(None), PasswordReset.expires_at > now,
    ).values(used_at=now).returning(PasswordReset.id))
    if consumed is None:
        return False
    update_password(db, user, password)
    return True


def update_password(db: Session, user: User, password: str) -> None:
    user.password_hash = hash_password(password)
    invalidate_resets(db, user.id)
    revoke_user_sessions(db, user.id)
    db.commit()
