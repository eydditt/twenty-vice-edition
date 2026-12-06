import smtplib

from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.config import SQLiteSettings, load_database_settings
from backend.database import database_engine, verify_database_target
from backend.migrations import initialize_sqlite
from backend.models import AuthRateLimit, Game, LoginSession, PasswordReset, TurnSubmission, User
from backend.security import digest_token


def pytest_collection_modifyitems(items):
    for item in items:
        file = item.path.name
        if file in {"test_backend.py", "test_game.py", "test_auth_email.py"} or (
            file == "test_practice_mode.py" and item.cls.__name__ != "SavedPracticeGameTests"
        ):
            item.add_marker(pytest.mark.portable)


@pytest.fixture(autouse=True)
def block_external_services(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("Tests may not contact an external model or SMTP server.")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", blocked)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", blocked)
    monkeypatch.setattr(smtplib.SMTP, "connect", blocked)
    monkeypatch.setattr(smtplib.SMTP_SSL, "connect", blocked)

@pytest.fixture
def sqlite_settings(tmp_path):
    return SQLiteSettings(Path(tmp_path) / "temporary.sqlite3")


@pytest.fixture(params=[
    pytest.param("sqlite", marks=pytest.mark.sqlite),
    pytest.param("postgresql", marks=pytest.mark.postgres),
])
def contract_settings(request, sqlite_settings):
    if request.param == "sqlite":
        return sqlite_settings
    import os

    if os.environ.get("RUN_POSTGRES_TESTS") != "1":
        pytest.skip("Enable the dedicated PostgreSQL test database.")
    settings = load_database_settings("test")
    assert settings.url.get_backend_name() == "postgresql"
    assert settings.database == "twenty_questions_test"
    return settings


@pytest.fixture
def database(contract_settings):
    engine = database_engine(contract_settings)
    if isinstance(contract_settings, SQLiteSettings):
        initialize_sqlite(engine)
    with engine.connect() as connection:
        verify_database_target(connection, contract_settings)
    tag = uuid4().hex
    yield engine, contract_settings, tag
    try:
        with Session(engine) as db, db.begin():
            players = db.scalars(select(User.id).where(User.email.contains(tag))).all()
            game_ids = select(Game.id).where(Game.user_id.in_(players))
            db.execute(delete(TurnSubmission).where(TurnSubmission.game_id.in_(game_ids)))
            db.execute(delete(Game).where(Game.user_id.in_(players)))
            db.execute(delete(LoginSession).where(LoginSession.user_id.in_(players)))
            db.execute(delete(PasswordReset).where(PasswordReset.user_id.in_(players)))
            db.execute(delete(User).where(User.id.in_(players)))
            db.execute(delete(AuthRateLimit).where(AuthRateLimit.key_digest.in_([
                digest_token(f"{tag}@example.com"), digest_token(f"Straße{tag}@example.com".casefold()),
                digest_token(f"fixture-{tag}"), digest_token(f"parallel-{tag}"),
            ])))
    finally:
        engine.dispose()
