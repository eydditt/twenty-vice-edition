from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier, Event
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, event, func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from backend.auth_config import AuthSettings
from backend.config import SQLiteSettings
from backend.database import database_engine
from backend.main import create_app
from backend.models import CampaignMission, CampaignRun, Game, GameTurnReservation, TurnSubmission, User
from twenty.models import Reply

pytestmark = pytest.mark.campaign
ORIGIN = "http://127.0.0.1:8401"
PASSWORD = "Synthetic campaign test password"
DISTRICT_IDS = [
    "ocean-drive", "neon-downtown", "vice-marina", "little-havana", "midnight-district",
    "southside-docks", "the-wetlands", "millionaires-island", "blacksite-09", "vice-tower",
]


@pytest.fixture
def campaign_db(database, monkeypatch):
    engine, settings, tag = database
    monkeypatch.setattr("backend.main.load_auth_settings", lambda: AuthSettings(ORIGIN, False, None))
    monkeypatch.setattr("twenty.rules.pick_secret", lambda: "elephant")
    monkeypatch.setattr("twenty.graph.ask_json", lambda *args: Reply(answer="yes"))
    yield engine, settings, tag
    with Session(engine) as db, db.begin():
        owners = select(User.id).where(User.email.contains(tag))
        db.execute(delete(CampaignMission).where(CampaignMission.user_id.in_(owners)))
        db.execute(delete(CampaignRun).where(CampaignRun.user_id.in_(owners)))


def browser(settings, tag):
    return TestClient(create_app(settings, enable_auth=True), base_url=ORIGIN, client=(f"fixture-{tag}", 50000))


def login(api, tag, *, second=False):
    prefix = "second-" if second else ""
    body = {"email": f"{prefix}{tag}@example.com", "password": PASSWORD}
    created = api.post("/auth/register", json={**body, "username": f"{'second' if second else 'pilot'}_{tag[:16]}"})
    assert created.status_code == 201, created.text
    signed = api.post("/auth/login", json=body)
    assert signed.status_code == 200
    api.headers["X-CSRF-Token"] = signed.headers["X-CSRF-Token"]
    return UUID(created.json()["id"])


def share(source, destination):
    destination.cookies.update(source.cookies)
    destination.headers["X-CSRF-Token"] = source.headers["X-CSRF-Token"]


def progress(api):
    response = api.get("/campaign")
    assert response.status_code == 200, response.text
    return response.json()


def mission(api, state, mode="practice", **extra):
    return api.post("/campaign/mission", json={
        "campaign_id": state["id"], "expected_revision": state["revision"], "mode": mode, **extra,
    })


def move(api, game, action="guess", value="elephant", identifier=None):
    return api.post(f"/games/{game}/" + action, json={
        "submission_id": str(identifier or uuid4()), "text": value,
    })


def assignments(db, run_id):
    return list(db.scalars(select(CampaignMission).where(CampaignMission.run_id == UUID(run_id))))


def concurrent(settings, tag, api, callback):
    ready = Barrier(2)

    def task(index):
        with browser(settings, tag) as other:
            share(api, other)
            ready.wait(timeout=10)
            return callback(other, index)

    with ThreadPoolExecutor(2) as pool:
        return list(pool.map(task, range(2)))


def test_campaign_starts_lazily_and_keeps_existing_history(campaign_db):
    engine, settings, tag = campaign_db
    with browser(settings, tag) as api:
        user = login(api, tag)
        with Session(engine) as db:
            assert db.scalar(select(CampaignRun).where(CampaignRun.user_id == user)) is None
        old = api.post("/games", json={"mode": "ai"}).json()
        assert move(api, old["id"]).json()["status"] == "won"
        legacy_active = api.post("/games", json={"mode": "practice"}).json()
        state = progress(api)
        assert state["name"] == "VICE CITY CAMPAIGN"
        assert state["current_level"] == state["total_levels"] - 9 == 1
        assert state["completed_levels"] == [] and state["unlocked_levels"] == [1]
        assert state["active_mission_id"] is None and state["revision"] == 0
        assert [d["id"] for d in state["districts"]] == DISTRICT_IDS
        assert [d["level"] for d in state["districts"]] == list(range(1, 11))
        assert [d["name"] for d in state["districts"]] == [
            "Ocean Drive", "Neon Downtown", "Vice Marina", "Little Havana", "Midnight District",
            "Southside Docks", "The Wetlands", "Millionaire's Island", "Blacksite 09", "Vice Tower",
        ]
        assert state["current_district"] == state["districts"][0]
        assert "campaign" not in api.get("/games/" + old["id"]).json()
        assert api.get("/games/" + legacy_active["id"]).json() == legacy_active
        assert api.get("/profile/stats").json()["wins"] == 1


def test_create_resume_leave_and_return_preserves_mystery(campaign_db):
    engine, settings, tag = campaign_db
    with browser(settings, tag) as api:
        login(api, tag)
        state = progress(api)
        created = mission(api, state, "ai")
        assert created.status_code == 200, created.text
        game = created.json()["game"]
        assert created.json()["resumed"] is False
        assert game["campaign"] == {"campaign_id": state["id"], "district_id": "ocean-drive", "level": 1}
        assert game["answer"] is None
        assert {"secret_id", "facts", "aliases", "prompt", "user_id"}.isdisjoint(game)
        with Session(engine) as db:
            secret = db.get(Game, UUID(game["id"])).state["secret_id"]
        updated = move(api, game["id"], "ask", "Is it an animal?").json()
        assert updated["moves_used"] == 1 and updated["history"][-1]["text"] == "yes"
        reading = progress(api)
        assert reading["active_mission_id"] == game["id"] and reading["active_mission_mode"] == "ai"
        resumed = mission(api, state, "practice").json()
        assert resumed == {"resumed": True, "game": updated}
        assert api.get("/games/" + game["id"]).json() == updated
        with Session(engine) as db:
            assert db.get(Game, UUID(game["id"])).state["secret_id"] == secret


def test_loss_retry_and_delayed_creation_are_revision_guarded(campaign_db):
    _, settings, tag = campaign_db
    with browser(settings, tag) as api:
        login(api, tag)
        initial = progress(api)
        old = mission(api, initial).json()["game"]
        for n in range(1, 21):
            response = move(api, old["id"], value="Pikachu")
            assert response.status_code == 200, response.text
            assert response.json()["moves_used"] == n
        assert response.json()["status"] == "lost" and response.json()["answer"] == "elephant"
        lost = progress(api)
        assert lost["revision"] == 1 and lost["current_level"] == 1
        assert lost["active_mission_id"] is None and lost["completed_levels"] == []
        assert mission(api, initial).status_code == 409
        retry = mission(api, lost, "ai").json()["game"]
        assert retry["id"] != old["id"] and retry["moves_used"] == 0
        assert retry["campaign"]["level"] == 1
        assert move(api, retry["id"]).json()["status"] == "won"
        won = progress(api)
        assert won["revision"] == 2 and won["current_level"] == 2
        assert won["unlocked_levels"] == [1, 2] and won["completed_levels"] == [1]
        assert mission(api, lost).status_code == 409
        assert progress(api)["active_mission_id"] is None
        assert api.get("/games/" + old["id"]).json()["status"] == "lost"
        assert api.get("/games/" + retry["id"]).json()["status"] == "won"
        assert progress(api) == won
        assert api.get("/profile/stats").json()["wins"] == 1
        assert api.get("/leaderboard").json()["player_rank"] is not None


def test_campaign_security_and_strict_mission_request(campaign_db):
    _, settings, tag = campaign_db
    with browser(settings, tag) as api, browser(settings, tag) as stranger:
        assert api.get("/campaign").status_code == 401
        assert api.post("/campaign/mission", json={"campaign_id": str(uuid4()), "expected_revision": 0, "mode": "practice"}).status_code == 401
        first = login(api, tag)
        state = progress(api)
        body = {"campaign_id": state["id"], "expected_revision": 0, "mode": "practice"}
        csrf = api.headers.pop("X-CSRF-Token")
        assert api.post("/campaign/mission", json=body).status_code == 403
        api.headers["X-CSRF-Token"] = csrf
        assert api.post("/campaign/mission", headers={"Origin": "https://untrusted.example"}, json=body).status_code == 403
        assert api.post("/campaign/mission", json={k: v for k, v in body.items() if k != "mode"}).status_code == 422
        for field, value in (("level", 10), ("district_id", "made-up"), ("user_id", str(first)), ("completed", True)):
            assert mission(api, state, **{field: value}).status_code == 422
        assert api.post("/games", json={"mode": "practice", "campaign_id": state["id"]}).status_code == 422
        assert api.patch("/campaign", json={"current_level": 10}).status_code == 405
        game = mission(api, state).json()["game"]
        login(stranger, tag, second=True)
        assert progress(stranger)["id"] != state["id"]
        assert mission(stranger, state).status_code == 409
        assert stranger.get("/games/" + game["id"]).status_code == 404
        assert move(stranger, game["id"]).status_code == 404
        assert progress(api)["current_level"] == 1


@pytest.mark.campaign_concurrency
def test_concurrent_initialization_and_creation(campaign_db):
    engine, settings, tag = campaign_db
    with browser(settings, tag) as api:
        user = login(api, tag)
        states = concurrent(settings, tag, api, lambda other, _: progress(other))
        assert states[0] == states[1]
        results = concurrent(settings, tag, api, lambda other, index: mission(other, states[0], ["ai", "practice"][index]))
        assert [r.status_code for r in results] == [200, 200]
        assert sorted(r.json()["resumed"] for r in results) == [False, True]
        assert results[0].json()["game"] == results[1].json()["game"]
        with Session(engine) as db:
            assert db.scalar(select(func.count()).select_from(CampaignRun).where(CampaignRun.user_id == user)) == 1
            assert len(assignments(db, states[0]["id"])) == 1


@pytest.mark.campaign_concurrency
@pytest.mark.parametrize("duplicate", [True, False], ids=["same-submission", "competing-submissions"])
def test_concurrent_wins_commit_one_completion(campaign_db, duplicate):
    engine, settings, tag = campaign_db
    with browser(settings, tag) as api:
        login(api, tag)
        state = progress(api)
        game = mission(api, state).json()["game"]["id"]
        ids = [uuid4(), uuid4()]
        if duplicate:
            ids[1] = ids[0]
        results = concurrent(settings, tag, api, lambda other, index: move(other, game, identifier=ids[index]))
        expected = [[200, 200], [200, 503]] if duplicate and isinstance(settings, SQLiteSettings) else (
            [[200, 200]] if duplicate else [[200, 409]]
        )
        assert sorted(r.status_code for r in results) in expected
        winner = next(i for i, r in enumerate(results) if r.status_code == 200)
        replay = move(api, game, identifier=ids[winner])
        assert replay.json() == results[winner].json()
        assert move(api, game, value="Pikachu", identifier=ids[winner]).status_code == 409
        assert progress(api)["revision"] == 1
        with Session(engine) as db:
            assert [(row.level, row.outcome) for row in assignments(db, state["id"])] == [(1, "won")]
            assert db.scalar(select(func.count()).select_from(TurnSubmission).where(TurnSubmission.game_id == UUID(game))) == 1


@pytest.mark.campaign_concurrency
def test_campaign_and_game_rollback_when_replay_insert_fails(campaign_db):
    engine, settings, tag = campaign_db
    with browser(settings, tag) as api:
        login(api, tag)
        state = progress(api)
        game = mission(api, state).json()["game"]["id"]
        submission = uuid4()

        def fail_after_flush(*args):
            raise SQLAlchemyError("Synthetic persistence failure")

        event.listen(TurnSubmission, "before_insert", fail_after_flush)
        try:
            assert move(api, game, identifier=submission).status_code == 503
        finally:
            event.remove(TurnSubmission, "before_insert", fail_after_flush)
        assert progress(api)["active_mission_id"] == game
        assert progress(api)["completed_levels"] == []
        assert api.get("/games/" + game).json()["moves_used"] == 0
        with Session(engine) as db:
            assert assignments(db, state["id"])[0].outcome is None
            assert db.get(TurnSubmission, (UUID(game), submission)) is None
        assert move(api, game, identifier=submission).json()["status"] == "won"
        assert progress(api)["completed_levels"] == [1]


def test_all_ten_levels_through_legal_moves_and_restart(campaign_db):
    engine, settings, tag = campaign_db
    games = []
    with browser(settings, tag) as api:
        login(api, tag)
        for level in range(1, 11):
            state = progress(api)
            assert state["current_level"] == level
            assert state["completed_levels"] == list(range(1, level))
            game = mission(api, state, "ai").json()["game"]["id"]
            assert move(api, game, "ask", "Is it an animal?").json()["history"][-1]["text"] == "yes"
            if level == 10:
                for _ in range(18):
                    assert move(api, game, value="Pikachu").status_code == 200
            victory = uuid4()
            won = move(api, game, identifier=victory)
            assert won.status_code == 200, won.text
            assert won.json()["status"] == "won" and won.json()["campaign"]["level"] == level
            assert won.json()["moves_used"] == (20 if level == 10 else 2)
            games.append(won.json())
        complete = progress(api)
        assert complete["status"] == "completed" and complete["current_level"] is None
        assert complete["current_district"] is None and complete["active_mission_id"] is None
        assert complete["completed_levels"] == complete["unlocked_levels"] == list(range(1, 11))
        assert complete["completed_count"] == complete["revision"] == 10
        assert complete["completion_title"] == "Vice Legend" and complete["completed_at"]
        assert mission(api, complete).status_code == 409
        assert move(api, game, identifier=victory).json() == games[-1]
        cookies = dict(api.cookies)
    with browser(settings, tag) as restarted:
        restarted.cookies.update(cookies)
        assert progress(restarted) == complete
        assert restarted.get("/profile/stats").json()["wins"] == 10
        assert [restarted.get("/games/" + item["id"]).json() for item in games] == games
    with Session(engine) as db:
        assert sorted((row.level, row.outcome) for row in assignments(db, complete["id"])) == [
            (level, "won") for level in range(1, 11)
        ]


def test_database_rejects_duplicate_and_cross_owner_mission_associations(campaign_db):
    engine, settings, tag = campaign_db
    with browser(settings, tag) as api, browser(settings, tag) as stranger:
        owner = login(api, tag)
        login(stranger, tag, second=True)
        state = progress(api)
        active = mission(api, state).json()["game"]["id"]
        own_game = UUID(api.post("/games", json={}).json()["id"])
        their_game = UUID(stranger.post("/games", json={}).json()["id"])
        run = UUID(state["id"])
        with Session(engine) as db:
            for game_id, level, outcome in [(own_game, 1, None), (their_game, 1, "lost"), (own_game, 11, "lost")]:
                with pytest.raises(IntegrityError), db.begin_nested():
                    db.add(CampaignMission(game_id=game_id, user_id=owner, run_id=run, level=level, outcome=outcome))
                    db.flush()
        assert move(api, active).status_code == 200
        with Session(engine) as db:
            with pytest.raises(IntegrityError), db.begin_nested():
                db.add(CampaignMission(game_id=own_game, user_id=owner, run_id=run, level=1, outcome="won"))
                db.flush()
        assert progress(api)["completed_levels"] == [1]


@pytest.mark.campaign_concurrency
@pytest.mark.sqlite
def test_slow_sqlite_model_allows_unrelated_campaign_write(sqlite_settings, monkeypatch):
    monkeypatch.setattr("backend.main.load_auth_settings", lambda: AuthSettings(ORIGIN, False, None))
    entered = Event()
    release = Event()

    def answer(*args):
        entered.set()
        assert release.wait(12)
        return Reply(answer="yes")

    monkeypatch.setattr("twenty.graph.ask_json", answer)
    tag = uuid4().hex
    with browser(sqlite_settings, tag) as api, browser(sqlite_settings, tag) as stranger:
        login(api, tag)
        login(stranger, tag, second=True)
        game = mission(api, progress(api), "ai").json()["game"]["id"]
        other_state = progress(stranger)
        with ThreadPoolExecutor(2) as pool:
            waiting = pool.submit(move, api, game, "ask", "Is it an animal?")
            try:
                assert entered.wait(6)
                other_mission = pool.submit(mission, stranger, other_state).result(timeout=2.5)
                assert other_mission.status_code == 200
            finally:
                release.set()
            assert waiting.result(timeout=8).json()["moves_used"] == 1
        assert progress(api)["current_level"] == 1


@pytest.mark.campaign_concurrency
@pytest.mark.sqlite
def test_expired_sqlite_worker_cannot_complete_campaign(sqlite_settings, monkeypatch):
    monkeypatch.setattr("backend.main.load_auth_settings", lambda: AuthSettings(ORIGIN, False, None))
    monkeypatch.setattr("twenty.rules.pick_secret", lambda: "elephant")
    entered = Event()
    release = Event()
    tag = uuid4().hex
    engine = database_engine(sqlite_settings)
    try:
        with browser(sqlite_settings, tag) as api, browser(sqlite_settings, tag) as other:
            login(api, tag)
            share(api, other)
            state = progress(api)
            game = mission(api, state).json()["game"]["id"]
            graph = api.app.state.game_service.graph
            invoke = graph.invoke

            def slow_guess(payload):
                entered.set()
                assert release.wait(12)
                return invoke(payload)

            monkeypatch.setattr(graph, "invoke", slow_guess)
            submission = uuid4()
            with ThreadPoolExecutor(1) as pool:
                waiting = pool.submit(move, api, game, identifier=submission)
                try:
                    assert entered.wait(6)
                    with Session(engine) as db, db.begin():
                        reservation = db.get(GameTurnReservation, (UUID(game), submission))
                        reservation.expires_at = datetime.now(UTC) - timedelta(seconds=1)
                    assert move(other, game).json()["status"] == "won"
                finally:
                    release.set()
                assert waiting.result(timeout=8).status_code == 409
            assert progress(other)["revision"] == 1
            with Session(engine) as db:
                assert db.get(TurnSubmission, (UUID(game), submission)) is None
                assert [(item.level, item.outcome) for item in assignments(db, state["id"])] == [(1, "won")]
    finally:
        engine.dispose()
