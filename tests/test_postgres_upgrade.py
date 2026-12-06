import importlib.util
import os
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy.exc import IntegrityError

from backend.config import ROOT, load_database_settings
from backend.database import database_engine, verify_database_target

pytestmark = pytest.mark.postgres


def revision(path):
    name = path.stem
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_forward_upgrade_and_downgrade_preserve_existing_ids():
    if os.environ.get("RUN_POSTGRES_TESTS") != "1":
        pytest.skip("Enable the dedicated PostgreSQL test database.")
    settings = load_database_settings("test")
    assert settings.database == "twenty_questions_test"
    engine = database_engine(settings)
    schema = "phase7b_" + uuid4().hex
    try:
        with engine.connect() as connection, connection.begin() as disposable:
            verify_database_target(connection, settings)
            connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
            connection.exec_driver_sql(f'SET LOCAL search_path TO "{schema}", public')
            versions = ROOT / "alembic" / "versions"
            first = revision(versions / "0001_initial_schema.py")
            second = revision(versions / "0002_auth_rate_limits.py")
            third = revision(versions / "0003_immutable_game_ids.py")
            with Operations.context(MigrationContext.configure(connection)):
                first.upgrade()
                second.upgrade()
                player = connection.exec_driver_sql(
                    "INSERT INTO users(email, username, password_hash) VALUES ('fixture@example.com','tester','fixture') RETURNING id"
                ).scalar_one()
                game = connection.exec_driver_sql("INSERT INTO games(user_id, state) VALUES (%s, '{}') RETURNING id", (player,)).scalar_one()
                third.upgrade()
                assert connection.exec_driver_sql("SELECT id FROM games").scalar_one() == game
                assert connection.exec_driver_sql("SELECT id FROM users").scalar_one() == player
                with pytest.raises(IntegrityError), connection.begin_nested():
                    connection.exec_driver_sql("UPDATE games SET id = gen_random_uuid()")
                third.downgrade()
                changed = connection.exec_driver_sql("UPDATE games SET id = gen_random_uuid() RETURNING id").scalar_one()
                assert changed != game
                with pytest.raises(IntegrityError), connection.begin_nested():
                    connection.exec_driver_sql("UPDATE users SET id = gen_random_uuid()")
                third.upgrade()
            disposable.rollback()
        with engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT to_regnamespace(%s)", (schema,)).scalar_one() is None
    finally:
        engine.dispose()
