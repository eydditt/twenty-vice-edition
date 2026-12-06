import importlib.util
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.util.exc import CommandError
from sqlalchemy import inspect, select

from backend.config import ROOT, SQLiteSettings
from backend.database import database_engine, verify_database_target
from backend.models import CampaignRun, Game, User

pytestmark = [pytest.mark.campaign, pytest.mark.campaign_migration]


def seed_history(connection):
    user_id = uuid4()
    game_id = uuid4()
    state = {"secret_id": "elephant", "practice": True, "status": "won", "used": 1, "hinted": False, "history": []}
    connection.execute(User.__table__.insert().values(
        id=user_id, email="history@example.com", username="History", password_hash="fixture",
    ))
    connection.execute(Game.__table__.insert().values(
        id=game_id, user_id=user_id, status="won", moves_used=1, state=state, completed_at=datetime.now(UTC),
    ))
    return user_id, game_id, state


def assert_legacy_history(connection, legacy):
    user, game, state = legacy
    assert connection.execute(select(User.id, User.username)).one() == (user, "History")
    assert connection.execute(select(Game.id, Game.user_id, Game.state, Game.status, Game.moves_used)).one() == (
        game, user, state, "won", 1,
    )


def sqlite_migrate(engine, method, revision):
    config = Config(str(ROOT / "alembic-sqlite.ini"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        method(config, revision)


@pytest.mark.sqlite
def test_sqlite_upgrade_preserves_history_and_guards_downgrade(sqlite_settings):
    engine = database_engine(sqlite_settings)
    try:
        before = "sqlite_0002_turn_reservations"
        sqlite_migrate(engine, command.upgrade, before)
        with engine.begin() as connection:
            legacy = seed_history(connection)
        sqlite_migrate(engine, command.upgrade, "head")
        with engine.connect() as connection:
            assert_legacy_history(connection, legacy)
            assert connection.execute(select(CampaignRun.id)).all() == []
        sqlite_migrate(engine, command.downgrade, before)
        assert "campaign_runs" not in inspect(engine).get_table_names()
        sqlite_migrate(engine, command.upgrade, "head")
        with engine.begin() as connection:
            connection.execute(CampaignRun.__table__.insert().values(user_id=legacy[0]))
        with pytest.raises(CommandError, match="Campaign data exists"):
            sqlite_migrate(engine, command.downgrade, before)
        with engine.connect() as connection:
            assert_legacy_history(connection, legacy)
            assert connection.execute(select(CampaignRun.user_id)).scalar_one() == legacy[0]
    finally:
        engine.dispose()


def revision(file):
    path = ROOT / "alembic" / "versions" / file
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.postgres
@pytest.mark.parametrize("contract_settings", ["postgresql"], indirect=True)
def test_postgres_upgrade_preserves_history_and_guards_downgrade(contract_settings):
    if isinstance(contract_settings, SQLiteSettings):
        raise AssertionError("PostgreSQL migration requires the PostgreSQL fixture")
    settings = contract_settings
    assert settings.database == "twenty_questions_test"
    engine = database_engine(settings)
    schema = "campaign_" + uuid4().hex
    try:
        with engine.connect() as connection, connection.begin() as disposable:
            verify_database_target(connection, settings)
            connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
            connection.exec_driver_sql(f'SET LOCAL search_path TO "{schema}", public')
            with Operations.context(MigrationContext.configure(connection)):
                for version in ("0001_initial_schema.py", "0002_auth_rate_limits.py", "0003_immutable_game_ids.py"):
                    revision(version).upgrade()
                legacy = seed_history(connection)
                campaign = revision("0004_campaign.py")
                campaign.upgrade()
                assert_legacy_history(connection, legacy)
                assert connection.execute(select(CampaignRun.id)).all() == []
                campaign.downgrade()
                assert "campaign_runs" not in inspect(connection).get_table_names(schema=schema)
                assert_legacy_history(connection, legacy)
                campaign.upgrade()
                connection.execute(CampaignRun.__table__.insert().values(user_id=legacy[0]))
                with pytest.raises(CommandError, match="Campaign data exists"):
                    campaign.downgrade()
                assert connection.execute(select(CampaignRun.user_id)).scalar_one() == legacy[0]
            disposable.rollback()
        with engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT to_regnamespace(%s)", (schema,)).scalar_one() is None
    finally:
        engine.dispose()
