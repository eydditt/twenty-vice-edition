import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from dotenv import dotenv_values
from pydantic import SecretStr
from sqlalchemy import URL

ROOT = Path(__file__).resolve().parents[1]
DatabaseMode = Literal["application", "test"]
APPLICATION_DATABASE = "twenty_questions"
TEST_DATABASE = "twenty_questions_test"
APPLICATION_ROLE = "twenty_game"


class DatabaseConfigurationError(RuntimeError):
    pass


@dataclass(frozen=True)
class DatabaseSettings:
    host: str
    port: int
    database: str
    username: str
    password: SecretStr

    @property
    def url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.username,
            password=self.password.get_secret_value(),
            host=self.host,
            port=self.port,
            database=self.database,
        )


@dataclass(frozen=True)
class SQLiteSettings:
    path: Path

    def __post_init__(self):
        if not self.path.is_absolute() or self.path.name == ":memory:":
            raise DatabaseConfigurationError("SQLite requires an absolute file path.")

    @property
    def url(self) -> URL:
        return URL.create("sqlite+pysqlite", database=str(self.path))


def default_sqlite_path() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return base / "TWENTY-Vice" / "data" / "twenty_questions.sqlite3"
    base = Path(os.environ.get("XDG_DATA_HOME", ""))
    if not base.is_absolute():
        base = Path.home() / ".local" / "share"
    return base / "twenty-vice" / "twenty_questions.sqlite3"


def load_database_settings(
    mode: DatabaseMode = "application", *, installed: bool = False,
) -> DatabaseSettings | SQLiteSettings:
    if installed:
        if mode != "application":
            raise DatabaseConfigurationError("Installed database settings cannot be used for tests.")
        return SQLiteSettings(default_sqlite_path().resolve())
    values = dotenv_values(ROOT / ".env.backend", interpolate=False)
    settings = {**values, **os.environ}
    dialect = settings.get("DB_ENGINE") or "postgresql"
    if dialect == "sqlite":
        key = "SQLITE_TEST_PATH" if mode == "test" else "SQLITE_PATH"
        value = settings.get(key)
        if not value:
            if mode == "test":
                raise DatabaseConfigurationError("Set SQLITE_TEST_PATH to a disposable database file.")
            return SQLiteSettings(default_sqlite_path().resolve())
        path = Path(value).expanduser()
        if not path.is_absolute():
            raise DatabaseConfigurationError("SQLite requires an absolute file path.")
        if mode == "test":
            application = Path(settings.get("SQLITE_PATH") or default_sqlite_path()).expanduser()
            same_file = path.exists() and application.exists() and path.samefile(application)
            if same_file or path.resolve() == application.resolve():
                raise DatabaseConfigurationError("SQLite tests require a separate disposable database file.")
        return SQLiteSettings(path.resolve())
    if dialect != "postgresql":
        raise DatabaseConfigurationError("DB_ENGINE must be postgresql or sqlite.")
    expected_database = APPLICATION_DATABASE if mode == "application" else TEST_DATABASE
    name_key = "DB_NAME" if mode == "application" else "TEST_DB_NAME"
    database = settings.get(name_key, expected_database)
    username = settings.get("DB_USER", APPLICATION_ROLE)
    if database != expected_database or username != APPLICATION_ROLE:
        raise DatabaseConfigurationError("Use the dedicated Twenty Questions database and role.")

    host = settings.get("DB_HOST", "127.0.0.1")
    try:
        port = int(settings.get("DB_PORT") or "5432")
    except ValueError:
        raise DatabaseConfigurationError("DB_PORT must be a valid TCP port.") from None
    if not host or not 1 <= port <= 65535:
        raise DatabaseConfigurationError("The database host or port is invalid.")

    password = settings.get("DB_PASSWORD")
    if not password:
        raise DatabaseConfigurationError("Set DB_PASSWORD in .env.backend or the environment.")

    return DatabaseSettings(host, port, database, username, SecretStr(password))
