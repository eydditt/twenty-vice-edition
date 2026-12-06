from alembic import context
from sqlalchemy.exc import SQLAlchemyError

from backend.config import DatabaseConfigurationError, DatabaseSettings, load_database_settings
from backend.database import database_engine, verify_database_target
from backend.models import Base


def include_object(object_, name, type_, reflected, compare_to):
    if type_ == "table":
        return name != "game_turn_reservations"
    return type_ != "index" or name not in {"uq_users_sqlite_email_ci", "uq_users_sqlite_username_ci"}


def migrate() -> None:
    mode = context.get_x_argument(as_dictionary=True).get("mode", "application")
    if mode not in ("application", "test"):
        raise SystemExit("Alembic mode must be application or test.")

    if context.is_offline_mode():
        context.configure(dialect_name="postgresql", target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
        return

    try:
        settings = load_database_settings(mode)
        if not isinstance(settings, DatabaseSettings):
            raise DatabaseConfigurationError("Use alembic-sqlite.ini for SQLite migrations.")
        engine = database_engine(settings)
        try:
            with engine.begin() as connection:
                verify_database_target(connection, settings)
                context.configure(
                    connection=connection, target_metadata=Base.metadata,
                    include_object=include_object,
                )
                with context.begin_transaction():
                    context.run_migrations()
        finally:
            engine.dispose()
    except DatabaseConfigurationError as error:
        raise SystemExit(str(error)) from None
    except SQLAlchemyError:
        raise SystemExit("Migration database operation failed. Check the connection and schema permissions.") from None


migrate()
