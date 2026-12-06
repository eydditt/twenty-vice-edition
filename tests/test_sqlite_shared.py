from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

import test_auth
import test_gameplay
from backend.config import SQLiteSettings
from backend.database import database_engine
from backend.migrations import initialize_sqlite

pytestmark = [pytest.mark.sqlite, pytest.mark.contract]


class SQLiteContract:
    __unittest_skip__ = False

    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.settings = SQLiteSettings(Path(temp.name) / "contract.sqlite3")
        cls.engine = database_engine(cls.settings)
        cls.addClassCleanup(cls.engine.dispose)
        initialize_sqlite(cls.engine)


def sqlite_contract(name, base, postgres_specific):
    behavior = {
        key: value for key, value in base.__dict__.items()
        if key.startswith("test_") and key not in postgres_specific
    }
    helpers = {
        key: value for key, value in base.__dict__.items()
        if not key.startswith(("test_", "__")) and key != "setUpClass"
    }
    return type(name, (SQLiteContract, base.__bases__[0]), {**helpers, **behavior, "__module__": __name__})


TestSQLiteAuthentication = sqlite_contract(
    "TestSQLiteAuthentication", test_auth.AuthenticationTests,
    {"test_player_ids_are_unique_and_immutable"},
)
TestSQLiteGameplay = sqlite_contract(
    "TestSQLiteGameplay", test_gameplay.GameplayTests,
    {"test_concurrent_duplicate_move_executes_once"},
)
