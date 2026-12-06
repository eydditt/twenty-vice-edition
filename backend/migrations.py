from alembic import command
from threading import Lock

from alembic.config import Config
from sqlalchemy.engine import Engine

from backend.config import ROOT

migration_lock = Lock()


def initialize_sqlite(engine: Engine) -> None:
    config = Config(str(ROOT / "alembic-sqlite.ini"))
    with migration_lock, engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA journal_mode = WAL")
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
