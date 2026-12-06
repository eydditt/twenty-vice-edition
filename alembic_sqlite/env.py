from alembic import context
from sqlalchemy.exc import SQLAlchemyError

from backend.config import DatabaseConfigurationError, SQLiteSettings, load_database_settings
from backend.database import database_engine
from backend.models import Base


def run(connection) -> None:
    if connection.dialect.name != "sqlite":
        raise DatabaseConfigurationError("SQLite migrations require SQLite.")
    connection.exec_driver_sql("BEGIN IMMEDIATE")
    context.configure(connection=connection, target_metadata=Base.metadata, transactional_ddl=True)
    with context.begin_transaction():
        context.run_migrations()


def migrate() -> None:
    supplied = context.config.attributes.get("connection")
    if supplied is not None:
        run(supplied)
        return
    mode = context.get_x_argument(as_dictionary=True).get("mode", "application")
    if mode not in ("application", "test") or context.is_offline_mode():
        raise SystemExit("SQLite migrations require a live application or test database.")
    try:
        settings = load_database_settings(mode)
        if not isinstance(settings, SQLiteSettings):
            raise DatabaseConfigurationError("Select DB_ENGINE=sqlite before migrating SQLite.")
        engine = database_engine(settings)
        try:
            with engine.begin() as connection:
                connection.exec_driver_sql("PRAGMA journal_mode = WAL")
                run(connection)
        finally:
            engine.dispose()
    except (DatabaseConfigurationError, SQLAlchemyError, OSError):
        raise SystemExit("SQLite migration failed. Check the selected database file and permissions.") from None


migrate()
