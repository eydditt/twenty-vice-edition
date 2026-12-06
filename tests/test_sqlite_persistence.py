from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import event, inspect
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.auth_config import AuthSettings
from backend.config import ROOT, DatabaseConfigurationError, SQLiteSettings, load_database_settings
from backend.database import database_engine
from backend.main import create_app
from backend.migrations import initialize_sqlite
from backend.models import Game, GameTurnReservation, TurnSubmission, User
from backend.services.authentication import register
from backend.services.gameplay import GameService, create_game
from twenty.models import Reply

pytestmark = pytest.mark.sqlite


@pytest.fixture
def sqlite_game(sqlite_settings, monkeypatch):
    engine = database_engine(sqlite_settings)
    initialize_sqlite(engine)
    monkeypatch.setattr("twenty.rules.pick_secret", lambda: "elephant")
    with Session(engine, expire_on_commit=False) as db:
        user = register(db, "pilot@example.com", "Pilot", "Synthetic test password")
        game = create_game(db, user.id, "ai")
    yield engine, user.id, game.id
    engine.dispose()


def play(engine, player, game, submission, question, action="ask"):
    with Session(engine) as db:
        return GameService().play(db, player, game, submission, action, question)


def expire(engine, game, submission):
    with Session(engine) as db, db.begin():
        db.get(GameTurnReservation, (game, submission)).expires_at = datetime.now(UTC) - timedelta(seconds=1)


def test_slow_model_releases_writer_and_pending_duplicate_is_retryable(sqlite_game, monkeypatch):
    engine, player, game = sqlite_game
    submission = uuid4()
    sent = Event()
    release = Event()
    calls = []

    def response(*args):
        calls.append(args)
        sent.set()
        assert release.wait(12)
        return Reply(answer="yes")

    monkeypatch.setattr("twenty.graph.ask_json", response)
    with ThreadPoolExecutor(2) as pool:
        original = pool.submit(play, engine, player, game, submission, "Is it an animal?")
        try:
            assert sent.wait(6)

            def unrelated_registration():
                with Session(engine) as db:
                    return register(db, "another@example.com", "Another", "Synthetic test password").id

            assert pool.submit(unrelated_registration).result(timeout=2)
            with pytest.raises(HTTPException) as same:
                play(engine, player, game, submission, "Is it an animal?")
            assert same.value.status_code == 503
            with pytest.raises(HTTPException) as changed:
                play(engine, player, game, submission, "Different question?")
            assert changed.value.status_code == 409
            with pytest.raises(HTTPException) as competing:
                play(engine, player, game, uuid4(), "Elephant", "guess")
            assert competing.value.status_code == 409
        finally:
            release.set()
        result = original.result(timeout=8)
    replay = play(engine, player, game, submission, "Is it an animal?")
    assert replay == result
    assert result.moves_used == 1 and len(calls) == 1


def test_replaced_worker_cannot_save_over_newer_move(sqlite_game, monkeypatch):
    engine, player, game = sqlite_game
    stale = uuid4()
    sent = Event()
    release = Event()

    def slow_reply(*args):
        sent.set()
        assert release.wait(12)
        return Reply(answer="no")

    monkeypatch.setattr("twenty.graph.ask_json", slow_reply)
    with ThreadPoolExecutor(1) as pool:
        original = pool.submit(play, engine, player, game, stale, "Is it an animal?")
        try:
            assert sent.wait(6)
            expire(engine, game, stale)
            newer = uuid4()
            result = play(engine, player, game, newer, "Elephant", "guess")
            assert result.status == "won" and result.moves_used == 1
        finally:
            release.set()
        with pytest.raises(HTTPException) as rejected:
            original.result(timeout=8)
    assert rejected.value.status_code == 409
    with Session(engine) as db:
        assert db.get(TurnSubmission, (game, stale)) is None
        assert db.get(TurnSubmission, (game, newer)).response["game"]["status"] == "won"
        assert db.get(Game, game).moves_used == 1


def test_abandoned_request_requires_expiry_and_deliberate_retry(sqlite_game, monkeypatch):
    engine, player, game = sqlite_game
    request = uuid4()
    calls = []

    def response(*args):
        calls.append(args)
        if len(calls) == 1:
            raise RuntimeError("Worker interrupted after provider request")
        return Reply(answer="yes")

    monkeypatch.setattr("twenty.graph.ask_json", response)
    with pytest.raises(RuntimeError):
        play(engine, player, game, request, "Is it an animal?")
    with Session(engine) as db:
        assert db.get(Game, game).moves_used == 0
        assert db.get(TurnSubmission, (game, request)) is None
    with pytest.raises(HTTPException) as waiting:
        play(engine, player, game, request, "Is it an animal?")
    assert waiting.value.status_code == 503
    expire(engine, game, request)
    with pytest.raises(HTTPException) as conflict:
        play(engine, player, game, request, "Different question?")
    assert conflict.value.status_code == 409
    result = play(engine, player, game, request, "Is it an animal?")
    assert result.moves_used == 1 and len(calls) == 2
    assert play(engine, player, game, request, "Is it an animal?") == result
    assert len(calls) == 2


def test_sqlite_upgrade_repeated_startup_and_corrupt_file(sqlite_settings, monkeypatch):
    monkeypatch.setattr("backend.main.load_auth_settings", lambda: AuthSettings(None, False, None))

    def unexpected(*args, **kwargs):
        raise AssertionError("Explicit SQLite must not connect to PostgreSQL.")

    monkeypatch.setattr("psycopg.connect", unexpected)
    engine = database_engine(sqlite_settings)
    try:
        config = Config(str(ROOT / "alembic-sqlite.ini"))
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "sqlite_0001_initial_schema")
        with Session(engine, expire_on_commit=False) as db:
            user = register(db, "stored@example.com", "Stored", "Synthetic test password")
            game = create_game(db, user.id, "practice")
        cookies = {}
        for _ in range(2):
            with TestClient(create_app(sqlite_settings, enable_auth=True), base_url="http://127.0.0.1:8401", cookies=cookies) as api:
                assert api.get("/health/db").status_code == 200
                if not cookies:
                    signed = api.post("/auth/login", json={"email": "stored@example.com", "password": "Synthetic test password"})
                    assert signed.status_code == 200
                    cookies = dict(api.cookies)
                assert api.get(f"/games/{game.id}").json() == game.model_dump(mode="json")
        with engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == (
                ScriptDirectory.from_config(config).get_current_head()
            )
            assert connection.exec_driver_sql("PRAGMA journal_mode").scalar_one() == "wal"
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
    finally:
        engine.dispose()
    path = sqlite_settings.path.with_name("bad.sqlite3")
    path.write_bytes(b"This is a corrupt fixture")
    with TestClient(create_app(SQLiteSettings(path))) as api:
        assert api.get("/health").status_code == 200
        failed = api.get("/health/db")
        assert failed.status_code == 503
        assert failed.json() == {"detail": "Database unavailable."}


def test_failed_sqlite_migration_is_atomic(sqlite_settings):
    engine = database_engine(sqlite_settings)

    def fail_after_creating_users(connection, cursor, statement, *args):
        if statement.lstrip().startswith("CREATE TABLE games"):
            raise SQLAlchemyError("Synthetic interrupted migration")

    try:
        event.listen(engine, "before_cursor_execute", fail_after_creating_users)
        with pytest.raises(SQLAlchemyError, match="interrupted migration"):
            initialize_sqlite(engine)
        event.remove(engine, "before_cursor_execute", fail_after_creating_users)
        assert inspect(engine).get_table_names() == []
        initialize_sqlite(engine)
        assert {"games", "users", "alembic_version"}.issubset(inspect(engine).get_table_names())
    finally:
        engine.dispose()


def test_installed_selection_ignores_developer_database(sqlite_settings, monkeypatch):
    monkeypatch.setenv("DB_ENGINE", "postgresql")
    monkeypatch.setenv("SQLITE_PATH", str(sqlite_settings.path))
    installed = sqlite_settings.path.with_name("installed.sqlite3")
    monkeypatch.setattr("backend.config.default_sqlite_path", lambda: installed)
    assert load_database_settings(installed=True).path == installed
    monkeypatch.setenv("DB_ENGINE", "sqlite")
    assert load_database_settings().path == sqlite_settings.path
    monkeypatch.setenv("SQLITE_TEST_PATH", str(sqlite_settings.path))
    with pytest.raises(DatabaseConfigurationError, match="separate"):
        load_database_settings("test")
    assert not installed.exists()
