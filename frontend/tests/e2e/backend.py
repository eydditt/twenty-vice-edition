import os
from pathlib import Path
import re
import sys
from unittest.mock import patch

import uvicorn
from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from backend.auth_config import AuthSettings, MailSettings
from backend.config import SQLiteSettings, load_database_settings
from backend.database import database_engine, verify_database_target
from backend.main import create_app
from backend.models import AuthRateLimit, CampaignMission, CampaignRun, Game, LoginSession, PasswordReset, TurnSubmission, User
from backend.security import digest_token

run_id = os.environ["VICE_E2E_ID"]
assert re.fullmatch(r"[a-f0-9]{12}", run_id)
capture = Path(os.environ["VICE_E2E_CAPTURE"])
sqlite_file = capture.with_name("twenty-vice-" + run_id + ".sqlite3")
sqlite = os.environ.get("VICE_E2E_SQLITE") == "1"
settings = SQLiteSettings(sqlite_file) if sqlite else load_database_settings("test")
engine = None if sqlite else database_engine(settings)
if engine is not None:
    assert settings.database == "twenty_questions_test"
    with engine.connect() as connection:
        verify_database_target(connection, settings)


def capture_reset(mail, recipient, url):
    if recipient.startswith("e2e-" + run_id + "-") and recipient.endswith("@example.com"):
        with capture.open("a", encoding="utf-8") as destination:
            destination.write(recipient + "\t" + url + "\n")


def cleanup():
    try:
        if engine is None:
            for suffix in ("", "-wal", "-shm", "-journal"):
                try:
                    sqlite_file.with_name(sqlite_file.name + suffix).unlink(missing_ok=True)
                except PermissionError:
                    if sys.argv[1:] != ["--cleanup"]:
                        raise
            return
        with Session(engine) as db, db.begin():
            players = db.execute(select(User.id, User.email).where(
                User.email.startswith("e2e-" + run_id + "-"), User.email.endswith("@example.com"),
            )).all()
            ids = [row.id for row in players]
            game_ids = select(Game.id).where(Game.user_id.in_(ids))
            db.execute(delete(TurnSubmission).where(TurnSubmission.game_id.in_(game_ids)))
            db.execute(delete(CampaignMission).where(CampaignMission.user_id.in_(ids)))
            db.execute(delete(CampaignRun).where(CampaignRun.user_id.in_(ids)))
            db.execute(delete(Game).where(Game.user_id.in_(ids)))
            db.execute(delete(LoginSession).where(LoginSession.user_id.in_(ids)))
            db.execute(delete(PasswordReset).where(PasswordReset.user_id.in_(ids)))
            db.execute(delete(User).where(User.id.in_(ids)))
            keys = [digest_token(row.email.casefold()) for row in players] + [digest_token(str(player_id)) for player_id in ids]
            keys.append(digest_token("browser-test-" + run_id))
            db.execute(delete(AuthRateLimit).where(AuthRateLimit.key_digest.in_(keys)))
    finally:
        if capture.name == "twenty-vice-" + run_id + ".txt":
            capture.unlink(missing_ok=True)
        if engine is not None:
            engine.dispose()


if sys.argv[1:] == ["--cleanup"]:
    cleanup()
    raise SystemExit(0)


auth = AuthSettings("http://127.0.0.1:3000", False, MailSettings("127.0.0.1", 1025, "none", "game@example.com"))
application = create_app(settings, enable_auth=True)


@application.middleware("http")
async def isolate_fixture_rate_limits(request, call_next):
    request.scope["client"] = ("browser-test-" + run_id, 50000)
    return await call_next(request)


with (
    patch("psycopg.connect", side_effect=AssertionError("SQLite fixture must stay embedded")) if sqlite else patch.dict(os.environ, {}),
    patch("backend.main.load_auth_settings", return_value=auth),
    patch("backend.services.email.send_reset_email", side_effect=capture_reset),
    patch("twenty.rules.pick_secret", return_value="elephant"),
    patch("twenty.llm._get_llm", return_value=ChatOpenAI(model="gpt-6-luna", api_key="offline-fixture", reasoning_effort="low", max_retries=0)),
    patch.object(ChatOpenAI, "invoke", return_value=AIMessage(content='{"answer":"yes"}')),
):
    try:
        uvicorn.run(application, host="127.0.0.1", port=int(os.environ.get("VICE_E2E_BACK_PORT", "18401")), proxy_headers=False)
    finally:
        cleanup()
