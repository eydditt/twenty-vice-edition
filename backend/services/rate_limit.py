from datetime import UTC, datetime, timedelta
from secrets import randbelow

from sqlalchemy import case, delete, or_
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from backend.models import AuthRateLimit
from backend.security import digest_token
from backend.transactions import is_sqlite

WINDOW_SECONDS = 900


def allow_attempt(db: Session, scope: str, key: str, limit: int) -> bool:
    now = datetime.now(UTC)
    expires_at = now + timedelta(seconds=WINDOW_SECONDS)
    bucket = AuthRateLimit
    expired = bucket.expires_at <= now
    if randbelow(128) == 0:
        db.execute(delete(bucket).where(expired))
        db.commit()

    insert = sqlite_insert if is_sqlite(db) else postgres_insert
    attempt = insert(bucket).values(scope=scope, key_digest=digest_token(key), attempts=1, expires_at=expires_at)
    allowed = db.scalar(attempt.on_conflict_do_update(
        index_elements=[bucket.scope, bucket.key_digest],
        set_={
            "attempts": case((expired, 1), else_=bucket.attempts + 1),
            "expires_at": case((expired, expires_at), else_=bucket.expires_at),
        },
        where=or_(expired, bucket.attempts < limit),
    ).returning(bucket.attempts))
    db.commit()
    return allowed is not None
