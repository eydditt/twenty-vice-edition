import os
import unittest
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import insert, inspect, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.config import ROOT, load_database_settings
from backend.database import database_engine, verify_database_target
from backend.main import create_app
from backend.models import Game, LoginSession, PasswordReset, TurnSubmission, User


@unittest.skipUnless(os.environ.get("RUN_POSTGRES_TESTS") == "1", "Enable the dedicated PostgreSQL test database.")
class PostgreSQLTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = load_database_settings("test")
        cls.engine = database_engine(cls.settings)
        cls.addClassCleanup(cls.engine.dispose)
        with cls.engine.connect() as connection:
            verify_database_target(connection, cls.settings)

    def setUp(self):
        self.session = Session(self.engine)
        self.addCleanup(self.session.close)

    def create_user(self, session):
        tag = uuid4().hex
        user = User(email=f"{tag}@example.test", username=f"player_{tag}", password_hash="fixture-hash")
        session.add(user)
        session.flush()
        return user

    def rejects(self, statement, sqlstate, constraint=None):
        with self.assertRaises(IntegrityError) as caught, self.session.begin_nested():
            self.session.execute(statement)
        self.assertEqual(caught.exception.orig.sqlstate, sqlstate)
        if constraint is not None:
            self.assertEqual(caught.exception.orig.diag.constraint_name, constraint)

    def test_connection_and_migration_head(self):
        migration = Config(str(ROOT / "alembic.ini"))
        head = ScriptDirectory.from_config(migration).get_current_head()
        self.assertEqual(self.session.execute(text("SELECT current_database()")).scalar_one(), "twenty_questions_test")
        self.assertEqual(self.session.execute(text("SELECT version_num FROM alembic_version")).scalar_one(), head)
        tables = inspect(self.engine).get_table_names()
        self.assertTrue({"users", "games", "sessions", "password_resets", "turn_submissions"}.issubset(tables))

    def test_player_uuid_is_unique_and_immutable(self):
        user = self.create_user(self.session)
        self.rejects(
            insert(User).values(id=user.id, email="new@example.test", username="different", password_hash="fixture"),
            "23505",
            "users_pkey",
        )
        self.rejects(update(User).where(User.id == user.id).values(id=uuid4()), "23514")
        self.assertIsNotNone(user.created_at.utcoffset())
        self.assertIsNotNone(user.updated_at.utcoffset())

    def test_case_insensitive_email_and_username_uniqueness(self):
        user = self.create_user(self.session)
        self.rejects(
            insert(User).values(email=user.email.upper(), username="other", password_hash="fixture"),
            "23505",
            "uq_users_email_ci",
        )
        self.rejects(
            insert(User).values(email="other@example.test", username=user.username.upper(), password_hash="fixture"),
            "23505",
            "uq_users_username_ci",
        )

    def test_unicode_casing_cannot_create_duplicate_accounts(self):
        self.session.add(User(email="straße@example.test", username="Élodie", password_hash="fixture"))
        self.session.flush()
        self.rejects(
            insert(User).values(email="STRASSE@example.test", username="other", password_hash="fixture"),
            "23505",
            "uq_users_email_ci",
        )
        self.rejects(
            insert(User).values(email="other@example.test", username="éLODIE", password_hash="fixture"),
            "23505",
            "uq_users_username_ci",
        )

    def test_foreign_keys_reject_missing_users_and_games(self):
        missing = uuid4()
        expires_at = datetime.now(UTC) + timedelta(hours=1)
        digest = sha256(b"synthetic-test-token").hexdigest()
        self.rejects(insert(Game).values(user_id=missing, state={}), "23503", "fk_games_user")
        self.rejects(
            insert(LoginSession).values(user_id=missing, token_digest=digest, expires_at=expires_at),
            "23503",
            "fk_sessions_user",
        )
        self.rejects(
            insert(PasswordReset).values(user_id=missing, token_digest=digest, expires_at=expires_at),
            "23503",
            "fk_password_resets_user",
        )
        self.rejects(
            insert(TurnSubmission).values(game_id=missing, submission_id=uuid4(), response={}),
            "23503",
            "fk_turn_submissions_game",
        )

    def test_game_status_move_limit_and_json_object_are_enforced(self):
        user = self.create_user(self.session)
        game = insert(Game).values(user_id=user.id, state={})
        self.rejects(game.values(status="invalid", completed_at=datetime.now(UTC)), "23514", "ck_games_status")
        self.rejects(game.values(moves_used=21), "23514", "ck_games_moves_used")
        self.rejects(game.values(state=[]), "23514", "ck_games_state_object")
        self.rejects(game.values(status="won"), "23514", "ck_games_completed_at")

    def test_jsonb_game_state_survives_commit_and_reconnect(self):
        snapshot = {"secret_id": "elephant", "history": [{"who": "host", "text": "yes"}], "used": 1}
        with Session(self.engine, expire_on_commit=False) as writer, writer.begin():
            user = self.create_user(writer)
            game = Game(user_id=user.id, state=snapshot, moves_used=1)
            writer.add(game)
            writer.flush()
            self.addCleanup(self.remove_committed_fixture, game.id, user.id)

        self.engine.dispose()
        with Session(self.engine) as reader:
            saved = reader.get(Game, game.id)
            self.assertEqual(saved.state, snapshot)
            self.assertEqual(saved.moves_used, 1)
            data_type = reader.execute(
                text("SELECT pg_typeof(state)::text FROM games WHERE id = :game_id"),
                {"game_id": game.id},
            ).scalar_one()
            self.assertEqual(data_type, "jsonb")

    def remove_committed_fixture(self, game_id, user_id):
        with Session(self.engine) as session, session.begin():
            game = session.get(Game, game_id)
            if game is not None:
                session.delete(game)
                session.flush()
            user = session.get(User, user_id)
            if user is not None:
                session.delete(user)

    def test_turn_submission_ids_are_unique_per_game(self):
        user = self.create_user(self.session)
        first = Game(user_id=user.id, state={})
        second = Game(user_id=user.id, state={})
        self.session.add_all([first, second])
        self.session.flush()
        submission = uuid4()
        create = insert(TurnSubmission).values(submission_id=submission, response={"used": 1})
        self.session.execute(create.values(game_id=first.id))
        self.rejects(create.values(game_id=first.id), "23505", "turn_submissions_pkey")
        self.session.execute(create.values(game_id=second.id))
        self.assertEqual(self.session.get(TurnSubmission, (second.id, submission)).response, {"used": 1})

    def test_health_endpoints_with_postgresql(self):
        with TestClient(create_app(self.settings)) as client:
            for path in ("/health", "/health/db"):
                with self.subTest(path=path):
                    response = client.get(path)
                    self.assertEqual((response.status_code, response.json()), (200, {"status": "ok"}))

    def test_postgresql_login_failure_returns_only_the_public_error(self):
        rejected_password = f"test-invalid-{uuid4().hex}"
        rejected = replace(self.settings, password=SecretStr(rejected_password))
        with TestClient(create_app(rejected)) as client:
            response = client.get("/health/db")
        self.assertEqual((response.status_code, response.json()), (503, {"detail": "Database unavailable."}))
        self.assertNotIn(rejected_password, response.text)
