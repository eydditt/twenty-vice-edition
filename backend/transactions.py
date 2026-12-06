from datetime import UTC, datetime

from sqlalchemy import func
from sqlalchemy.orm import Session


def is_sqlite(db: Session) -> bool:
    return db.get_bind().dialect.name == "sqlite"


def begin_write(db: Session) -> None:
    if is_sqlite(db):
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")


def database_now(db: Session):
    return datetime.now(UTC) if is_sqlite(db) else func.clock_timestamp()
