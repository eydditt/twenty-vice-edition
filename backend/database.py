from collections.abc import Iterator
import os
from pathlib import Path
from sqlite3 import LEGACY_TRANSACTION_CONTROL
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session, sessionmaker

from backend.config import DatabaseConfigurationError, DatabaseSettings, SQLiteSettings

DATABASE_UNAVAILABLE = "Database unavailable."


def database_engine(settings: DatabaseSettings | SQLiteSettings) -> Engine:
    if isinstance(settings, SQLiteSettings):
        path = settings.path
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            if not path.is_file():
                raise DatabaseConfigurationError("SQLite requires a regular database file.") from None
        else:
            os.close(descriptor)
        engine = create_engine(
            settings.url, connect_args={"timeout": 3, "autocommit": LEGACY_TRANSACTION_CONTROL},
            hide_parameters=True, pool_timeout=3,
        )

        @event.listens_for(engine, "connect")
        def configure_sqlite(connection, _):
            connection.execute("PRAGMA foreign_keys = ON")
            connection.create_function("casefold", 1, str.casefold, deterministic=True)

        return engine
    return create_engine(
        settings.url,
        connect_args={"connect_timeout": 3, "options": "-c timezone=UTC"},
        hide_parameters=True,
        pool_pre_ping=True,
        pool_timeout=3,
    )


def verify_database_target(connection: Connection, settings: DatabaseSettings | SQLiteSettings) -> None:
    if isinstance(settings, SQLiteSettings):
        path = next((row[2] for row in connection.exec_driver_sql("PRAGMA database_list") if row[1] == "main"), None)
        if not path or Path(path).resolve() != settings.path.resolve():
            raise DatabaseConfigurationError("The connection must use the selected SQLite database file.")
        return
    target = connection.execute(text(
        "SELECT current_database(), current_user, rolsuper, rolcreatedb, "
        "rolcreaterole, rolreplication, rolbypassrls FROM pg_roles WHERE rolname = current_user"
    )).one()
    if target[:2] != (settings.database, settings.username) or any(target[2:]):
        raise DatabaseConfigurationError("The connection must use the dedicated database and unprivileged role.")


def get_session(request: Request) -> Iterator[Session]:
    factory: sessionmaker[Session] | None = request.app.state.session_factory
    if factory is None:
        raise HTTPException(status_code=503, detail=DATABASE_UNAVAILABLE)
    with factory() as session:
        yield session


DatabaseSession = Annotated[Session, Depends(get_session)]
