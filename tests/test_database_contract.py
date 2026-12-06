from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.auth_config import AuthSettings, MailSettings
from backend.main import create_app
from backend.models import Game, PasswordReset, User
from backend.security import digest_token
from backend.services.gameplay import create_game
from backend.services.statistics import leaderboard, player_stats

pytestmark = pytest.mark.contract
ORIGIN = "http://127.0.0.1:8401"
PASSWORD = "Synthetic password for testing"
NEW_PASSWORD = "Replacement password for testing"


def client(settings, tag):
    return TestClient(create_app(settings, enable_auth=True), base_url=ORIGIN, client=(tag, 50000))


def register(client, tag, email=None, username="TestPilot"):
    return client.post("/auth/register", json={
        "email": email or f"{tag}@example.com", "username": f"{username}{tag[:10]}", "password": PASSWORD,
    })


def test_immutable_ids_and_foreign_keys(database, monkeypatch):
    engine, settings, tag = database
    monkeypatch.setattr("backend.main.load_auth_settings", lambda: AuthSettings(ORIGIN, False, None))
    with client(settings, f"fixture-{tag}") as api:
        result = register(api, tag)
        assert result.status_code == 201
        assert "id" in result.json()
        auth = api.post("/auth/login", json={"email": f"{tag}@example.com", "password": PASSWORD})
        csrf = {"X-CSRF-Token": auth.headers["X-CSRF-Token"]}
        assert api.patch("/auth/me", headers=csrf, json={"id": str(uuid4())}).status_code == 405
        created = api.post("/games", json={"mode": "practice"}, headers=csrf)
        assert created.status_code == 201
        assert api.patch(f"/games/{created.json()['id']}", headers=csrf, json={"id": str(uuid4())}).status_code == 405
    with Session(engine) as db:
        user = db.scalar(select(User).where(User.email == f"{tag}@example.com"))
        game = db.scalar(select(Game).where(Game.user_id == user.id))
        for model, record_id in [(User, user.id), (Game, game.id)]:
            with pytest.raises(IntegrityError), db.begin_nested():
                db.execute(update(model).where(model.id == record_id).values(id=uuid4()))
        with pytest.raises(IntegrityError), db.begin_nested():
            db.add(Game(user_id=uuid4(), state=game.state))
            db.flush()
        assert db.get(Game, game.id).created_at.tzinfo == UTC
        assert db.get(Game, game.id).state["used"] == 0


def test_unicode_email_casefold_and_username_updates(database, monkeypatch):
    _, settings, tag = database
    monkeypatch.setattr("backend.main.load_auth_settings", lambda: AuthSettings(ORIGIN, False, None))
    with client(settings, f"fixture-{tag}") as api:
        assert register(api, tag, f"Straße{tag}@example.com").status_code == 201
        variant = f"STRASSE{tag.upper()}@example.com"
        duplicate = register(api, tag, variant, "OtherPilot")
        assert duplicate.status_code == 409
        auth = api.post("/auth/login", json={"email": variant, "password": PASSWORD})
        assert auth.status_code == 200
        csrf = {"X-CSRF-Token": auth.headers["X-CSRF-Token"]}
        renamed = api.patch("/profile/username", headers=csrf, json={"username": f"Renamed{tag[:10]}"})
        assert renamed.status_code == 200
        conflict = register(api, tag, f"{tag}@example.com", "RENAMED")
        assert conflict.status_code == 409


def test_reset_token_consumed_once_by_independent_clients(database, monkeypatch):
    engine, settings, tag = database
    monkeypatch.setattr("backend.main.load_auth_settings", lambda: AuthSettings(
        ORIGIN, False, MailSettings("127.0.0.1", 1025, "none", "game@example.com"),
    ))
    urls = []
    monkeypatch.setattr("backend.services.email.send_reset_email", lambda _, __, url: urls.append(url))
    with client(settings, f"fixture-{tag}") as api:
        assert register(api, tag).status_code == 201
        payload = {"email": f"{tag}@example.com", "password": PASSWORD}
        assert api.post("/auth/login", json=payload).status_code == 200
        assert api.post("/auth/forgot-password", json={"email": payload["email"]}).status_code == 202
        token = urls[0].split("#token=")[1]
        ready = Barrier(2)

        def reset():
            with client(settings, f"parallel-{tag}") as other:
                ready.wait(timeout=10)
                return other.post("/auth/reset-password", json={"token": token, "new_password": NEW_PASSWORD}).status_code

        with ThreadPoolExecutor(2) as pool:
            attempts = [pool.submit(reset), pool.submit(reset)]
            assert sorted(attempt.result(timeout=15) for attempt in attempts) == [204, 400]
        assert api.get("/auth/me").status_code == 401
        assert api.post("/auth/login", json={**payload, "password": NEW_PASSWORD}).status_code == 200
    with Session(engine) as db:
        row = db.scalar(select(PasswordReset).where(PasswordReset.token_digest == digest_token(token)))
        assert row.used_at.tzinfo == UTC
        assert (row.expires_at - row.created_at).total_seconds() == pytest.approx(1800, abs=2)


def test_json_snapshot_rollback_and_utc(database):
    engine, _, tag = database
    with Session(engine, expire_on_commit=False) as db:
        player = User(email=f"{tag}@example.com", username=f"test{tag}", password_hash="test-fixture")
        db.add(player)
        db.commit()
        game = create_game(db, player.id, "practice")
        original = dict(db.get(Game, game.id).state)
        row = db.get(Game, game.id)
        row.state = {"invalid": True}
        instant = datetime(2025, 1, 1, tzinfo=UTC) + timedelta(hours=8)
        row.updated_at = instant
        db.flush()
        db.rollback()
    with Session(engine) as db:
        row = db.get(Game, game.id)
        assert row.state == original
        assert row.created_at.tzinfo == row.updated_at.tzinfo == UTC
        assert row.updated_at != instant


def test_rank_ties_pagination_and_rounding_match_the_contract(database):
    engine, _, tag = database
    first = uuid4().int & ~255
    ids = [UUID(int=first + n) for n in range(4)]
    now = datetime.now(UTC)
    with Session(engine) as db, db.begin():
        for player, player_id in enumerate(ids):
            db.add(User(id=player_id, email=f"{player}-{tag}@example.com", username=f"rank{player}{tag}", password_hash="test"))
            db.flush()
            moves = [10] * 7 + [11] if player < 2 else [12] * 8 if player == 2 else []
            for count in moves:
                db.add(Game(user_id=player_id, state={"used": count}, status="won", moves_used=count, completed_at=now))
            db.add(Game(user_id=player_id, state={"used": 20}, status="lost", moves_used=20, completed_at=now))
    with Session(engine) as db:
        page = leaderboard(db, ids[0], 2, 0)
        entries = list(page.items)
        while page.has_more:
            page = leaderboard(db, ids[0], 2, page.offset + 2)
            entries.extend(page.items)
        assert [entry.player_id for entry in entries if entry.player_id in ids] == ids
        assert page.player_rank == next(entry.rank for entry in entries if entry.player_id == ids[0])
        stats = player_stats(db, ids[0])
        assert (stats.wins, stats.losses, stats.completed_games) == (8, 1, 9)
        assert (stats.average_winning_moves, stats.best_win_moves) == (10.12, 10)
        assert player_stats(db, ids[-1]).average_winning_moves is None
