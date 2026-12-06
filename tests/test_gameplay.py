from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
import os
import unittest
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import delete, event, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.config import load_database_settings
from backend.database import database_engine, verify_database_target
from backend.main import create_app
from backend.models import Game, LoginSession, TurnSubmission, User
from backend.security import csrf_token
from backend.services.sessions import SESSION_COOKIE, create_session
from test_game import assert_useful_fallback_hint
from twenty.llm import BadReply
from twenty.models import Hint, Reply

ORIGIN = "http://127.0.0.1:8401"
SENSITIVE_KEYS = {
    "secret_id", "facts", "state", "turn", "prompt", "api_key", "password_hash",
    "token_digest", "request_digest", "session", "email", "user_id",
}


@unittest.skipUnless(os.environ.get("RUN_POSTGRES_TESTS") == "1", "Enable the dedicated PostgreSQL test database.")
class GameplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = load_database_settings("test")
        cls.engine = database_engine(cls.settings)
        cls.addClassCleanup(cls.engine.dispose)
        with cls.engine.connect() as connection:
            verify_database_target(connection, cls.settings)

    def setUp(self):
        self.players = []
        self.addCleanup(self.clean_fixtures)
        self.enterContext(patch("twenty.rules.pick_secret", return_value="elephant"))
        self.model = self.enterContext(patch("twenty.graph.ask_json", side_effect=AssertionError("Unexpected model call")))
        self.application = create_app(self.settings, enable_auth=True)

    def clean_fixtures(self):
        with Session(self.engine) as db, db.begin():
            game_ids = select(Game.id).where(Game.user_id.in_(self.players))
            db.execute(delete(TurnSubmission).where(TurnSubmission.game_id.in_(game_ids)))
            db.execute(delete(Game).where(Game.user_id.in_(self.players)))
            db.execute(delete(LoginSession).where(LoginSession.user_id.in_(self.players)))
            db.execute(delete(User).where(User.id.in_(self.players)))

    def player(self):
        tag = uuid4().hex[:20]
        with Session(self.engine, expire_on_commit=False) as db, db.begin():
            user = User(username=f"player_{tag}", email=f"{tag}@example.com", password_hash="test-fixture")
            db.add(user)
            db.flush()
            self.players.append(user.id)
            token = create_session(db, user.id)
        return user.id, token

    def client(self, token=None, application=None):
        client = TestClient(application or self.application, base_url=ORIGIN)
        if token:
            client.cookies.set(SESSION_COOKIE, token)
            client.headers["X-CSRF-Token"] = csrf_token(token)
        return client

    def signed_in(self):
        player_id, token = self.player()
        return player_id, token, self.enterContext(self.client(token))

    def create_game(self, client, mode="practice"):
        response = client.post("/games", json={"mode": mode})
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def move(self, client, game_id, action, value=None, submission_id=None):
        payload = {"submission_id": str(submission_id or uuid4())}
        if action != "hint":
            payload["text"] = value
        return client.post(f"/games/{game_id}/{action}", json=payload)

    def advance(self, client, game_id, moves):
        for _ in range(moves):
            response = self.move(client, game_id, "guess", "Pikachu")
            self.assertEqual(response.status_code, 200, response.text)

    def assert_public(self, value):
        if isinstance(value, dict):
            self.assertFalse(SENSITIVE_KEYS & value.keys())
            for child in value.values():
                self.assert_public(child)
        elif isinstance(value, list):
            for child in value:
                self.assert_public(child)

    def seed_result(self, user_id, status, used):
        with Session(self.engine) as db, db.begin():
            game = Game(
                user_id=user_id, status=status, moves_used=used,
                state={"secret_id": "elephant", "status": status, "used": used, "history": [], "practice": True},
                completed_at=datetime.now(UTC) if status != "playing" else None,
            )
            db.add(game)

    def test_all_game_and_statistics_endpoints_require_authentication(self):
        game_id = uuid4()
        with self.client() as client:
            for path in ("/games/latest", "/games/history", f"/games/{game_id}", "/profile/stats", "/leaderboard"):
                self.assertEqual(client.get(path).status_code, 401, path)
            self.assertEqual(client.post("/games", json={}).status_code, 401)
            for action in ("ask", "guess", "hint"):
                self.assertEqual(self.move(client, game_id, action, "Pikachu").status_code, 401)

    def test_game_creation_and_moves_require_csrf_and_trusted_origin(self):
        _, token, client = self.signed_in()
        game = self.create_game(client)
        client.headers.pop("X-CSRF-Token")
        self.assertEqual(client.post("/games", json={}).status_code, 403)
        for action in ("ask", "guess", "hint"):
            self.assertEqual(self.move(client, game["id"], action, "Pikachu").status_code, 403)
        denied = client.post("/games", json={}, headers={
            "X-CSRF-Token": csrf_token(token), "Origin": "https://example.org",
        })
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(client.get(f"/games/{game['id']}").json()["moves_used"], 0)

    def test_create_unique_games_with_owned_private_state_and_safe_public_response(self):
        player_id, _, client = self.signed_in()
        first = self.create_game(client)
        second = self.create_game(client)
        self.assertNotEqual(UUID(first["id"]), UUID(second["id"]))
        self.assertEqual(first["category"], "animal")
        self.assertEqual((first["status"], first["moves_used"], first["remaining_moves"]), ("playing", 0, 20))
        self.assertEqual((first["answer"], first["completed_at"], first["history"]), (None, None, []))
        self.assert_public(first)
        self.assertNotIn("elephant", str(first).lower())
        with Session(self.engine) as db:
            saved = db.get(Game, UUID(first["id"]))
            self.assertEqual(saved.user_id, player_id)
            self.assertEqual(saved.state["secret_id"], "elephant")
            self.assertTrue(saved.state["practice"])

    def test_cross_player_reads_moves_and_replays_return_not_found(self):
        _, _, owner = self.signed_in()
        _, _, stranger = self.signed_in()
        game = self.create_game(owner)
        submission = uuid4()
        self.assertEqual(self.move(owner, game["id"], "ask", "Is it an animal?", submission).status_code, 200)
        self.assertEqual(stranger.get(f"/games/{game['id']}").status_code, 404)
        self.assertEqual(self.move(stranger, game["id"], "ask", "Is it an animal?", submission).status_code, 404)
        self.assertEqual(self.move(stranger, game["id"], "guess", "elephant").status_code, 404)
        self.assertEqual(owner.get(f"/games/{game['id']}").json()["moves_used"], 1)

    def test_latest_history_pagination_and_completed_games_are_owner_scoped(self):
        _, _, owner = self.signed_in()
        _, _, stranger = self.signed_in()
        self.assertEqual(owner.get("/games/latest").status_code, 404)
        old = self.create_game(owner)
        self.assertEqual(self.move(owner, old["id"], "guess", "elephant").json()["status"], "won")
        newest = self.create_game(owner)
        foreign = self.create_game(stranger)
        self.assertEqual(owner.get("/games/latest").json()["id"], newest["id"])
        self.assertEqual(stranger.get("/games/latest").json()["id"], foreign["id"])
        first_page = owner.get("/games/history", params={"limit": 1}).json()
        second_page = owner.get("/games/history", params={"limit": 1, "offset": 1}).json()
        self.assertEqual([item["id"] for item in first_page["items"]], [newest["id"]])
        self.assertTrue(first_page["has_more"])
        self.assertEqual([item["id"] for item in second_page["items"]], [old["id"]])
        self.assertEqual(second_page["items"][0]["answer"], "elephant")
        self.assertFalse(second_page["has_more"])
        self.assertEqual(owner.get("/games/history", params={"limit": 51}).status_code, 422)

    def test_practice_questions_guessing_and_distinct_game_state(self):
        _, _, client = self.signed_in()
        first = self.create_game(client)
        second = self.create_game(client)
        asked = self.move(client, first["id"], "ask", "  Is it\tan animal?  ").json()
        self.assertEqual(asked["history"], [
            {"who": "you", "text": "Is it an animal?"}, {"who": "host", "text": "yes"},
        ])
        wrong = self.move(client, first["id"], "guess", "Pikachu").json()
        self.assertEqual((wrong["status"], wrong["moves_used"], wrong["remaining_moves"]), ("playing", 2, 18))
        self.assertEqual(wrong["history"][-2], {"who": "you", "text": "Is it Pikachu?"})
        self.assertIsNone(wrong["answer"])
        self.assertEqual(client.get(f"/games/{second['id']}").json()["history"], [])
        self.model.assert_not_called()

    def test_invalid_input_and_rejected_move_do_not_consume_moves(self):
        _, _, client = self.signed_in()
        game_id = self.create_game(client)["id"]
        for action, text in (("ask", " x "), ("guess", "a" * 201), ("ask", 25), ("guess", None)):
            with self.subTest(action=action, text=text):
                self.assertEqual(self.move(client, game_id, action, text).status_code, 422)
        self.assertEqual(client.post(f"/games/{game_id}/ask", json={"text": "Is it alive?"}).status_code, 422)
        supplied_secret = client.post("/games", json={"secret_id": "elephant"})
        self.assertEqual(supplied_secret.status_code, 422)
        self.assertNotIn("elephant", supplied_secret.text)
        self.assertNotIn("secret_id", supplied_secret.text)
        self.assertEqual(self.move(client, game_id, "hint").status_code, 409)
        self.assertEqual(client.get(f"/games/{game_id}").json()["moves_used"], 0)
        self.assertEqual(self.move(client, game_id, "ask", "a" * 200).status_code, 200)

    def test_hint_unlocks_and_cannot_be_used_twice(self):
        _, _, client = self.signed_in()
        game_id = self.create_game(client)["id"]
        self.advance(client, game_id, 9)
        self.assertEqual(self.move(client, game_id, "hint").status_code, 409)
        tenth = self.move(client, game_id, "guess", "Pikachu").json()
        self.assertTrue(tenth["hint_available"])
        hint = self.move(client, game_id, "hint").json()
        self.assertEqual((hint["moves_used"], hint["hint_used"], hint["hint_available"]), (11, True, False))
        assert_useful_fallback_hint(self, "elephant", hint["history"][-1]["text"])
        self.assertEqual(self.move(client, game_id, "hint").status_code, 409)

    def test_winning_on_move_twenty_and_replay_after_completion(self):
        _, _, client = self.signed_in()
        game_id = self.create_game(client)["id"]
        self.advance(client, game_id, 19)
        submission = uuid4()
        final = self.move(client, game_id, "guess", "elephants", submission).json()
        self.assertEqual((final["status"], final["moves_used"], final["answer"]), ("won", 20, "elephant"))
        self.assertIsNotNone(final["completed_at"])
        self.assertEqual(len(final["history"]), 40)
        replay = self.move(client, game_id, "guess", "elephants", submission)
        self.assertEqual(replay.json(), final)
        for action in ("ask", "guess", "hint"):
            self.assertEqual(self.move(client, game_id, action, "Pikachu").status_code, 409)
        self.assertEqual(client.get(f"/games/{game_id}").json(), final)

    def test_losing_on_move_twenty_reveals_only_after_completion(self):
        _, _, client = self.signed_in()
        game_id = self.create_game(client)["id"]
        self.advance(client, game_id, 19)
        self.assertIsNone(client.get(f"/games/{game_id}").json()["answer"])
        final = self.move(client, game_id, "guess", "Pikachu").json()
        self.assertEqual((final["status"], final["moves_used"], final["answer"]), ("lost", 20, "elephant"))
        self.assertEqual(len(final["history"]), 41)
        self.assertEqual(final["history"][-1], {"who": "host", "text": "Out of questions. It was elephant."})
        self.assertEqual(self.move(client, game_id, "guess", "elephant").status_code, 409)

    def test_ai_host_replies_and_model_failure_fallback(self):
        _, _, client = self.signed_in()
        game_id = self.create_game(client, "ai")["id"]
        self.model.side_effect = [Reply(answer="sometimes"), BadReply("private marker")]
        first = self.move(client, game_id, "ask", "Is it wet?").json()
        second = self.move(client, game_id, "ask", "Is it a pet?").json()
        self.assertEqual(first["history"][-1]["text"], "sometimes")
        self.assertEqual(second["history"][-1]["text"], "unclear")
        self.assertEqual(second["moves_used"], 2)
        self.assertNotIn("private marker", str(second))
        self.assert_public(second)

    def test_ai_hint_cannot_expose_an_obfuscated_alias(self):
        _, _, client = self.signed_in()
        with patch("twenty.rules.pick_secret", return_value="doge"):
            game_id = self.create_game(client, "ai")["id"]
        self.advance(client, game_id, 10)
        self.model.side_effect = [Hint(hint="It features Ka-bo su.")]
        hint = self.move(client, game_id, "hint").json()
        assert_useful_fallback_hint(self, "doge", hint["history"][-1]["text"])
        self.assertIsNone(hint["answer"])
        self.assert_public(hint)

    def test_restart_restores_saved_state_without_duplicate_history(self):
        _, token = self.player()
        with self.client(token) as client:
            game_id = self.create_game(client)["id"]
            self.advance(client, game_id, 10)
            saved = self.move(client, game_id, "hint").json()
            self.assertEqual(saved["moves_used"], 11)
        restarted = create_app(self.settings, enable_auth=True)
        with self.client(token, restarted) as client:
            self.assertEqual(client.get("/games/latest").json(), saved)
            next_turn = self.move(client, game_id, "ask", "Is it an animal?").json()
            self.assertEqual(next_turn["history"][:22], saved["history"])
            self.assertEqual(len(next_turn["history"]), 24)
            self.assertEqual((next_turn["moves_used"], next_turn["hint_used"]), (12, True))
        with Session(self.engine) as db:
            game = db.get(Game, UUID(game_id))
            self.assertEqual((game.state["status"], game.state["used"]), (game.status, game.moves_used))
            self.assertNotIn("turn", game.state)

    def test_replay_returns_original_response_and_mismatched_data_is_rejected(self):
        _, _, client = self.signed_in()
        game_id = self.create_game(client)["id"]
        submission = uuid4()
        first = self.move(client, game_id, "ask", "Is it an animal?", submission).json()
        self.advance(client, game_id, 1)
        self.assertEqual(self.move(client, game_id, "ask", "Is it an animal?", submission).json(), first)
        self.assertEqual(self.move(client, game_id, "ask", "Is it alive?", submission).status_code, 409)
        self.assertEqual(self.move(client, game_id, "guess", "Is it an animal?", submission).status_code, 409)
        self.assertEqual(client.get(f"/games/{game_id}").json()["moves_used"], 2)

    def test_concurrent_duplicate_move_executes_once(self):
        _, token, client = self.signed_in()
        game_id = self.create_game(client, "ai")["id"]
        self.model.side_effect = [Reply(answer="yes")]
        submission = uuid4()
        with ThreadPoolExecutor(max_workers=2) as pool:
            def send(_):
                with self.client(token, create_app(self.settings, enable_auth=True)) as concurrent_client:
                    return self.move(concurrent_client, game_id, "ask", "Is it an animal?", submission)

            results = list(pool.map(send, range(2)))
        self.assertEqual([result.status_code for result in results], [200, 200])
        self.assertEqual(results[0].json(), results[1].json())
        self.assertEqual(results[0].json()["moves_used"], 1)
        self.model.assert_called_once()

    def test_concurrent_moves_stop_at_twenty(self):
        _, token, client = self.signed_in()
        game_id = self.create_game(client)["id"]
        self.advance(client, game_id, 19)
        with ThreadPoolExecutor(max_workers=2) as pool:
            def send(_):
                with self.client(token, create_app(self.settings, enable_auth=True)) as concurrent_client:
                    return self.move(concurrent_client, game_id, "guess", "Pikachu").status_code

            statuses = sorted(pool.map(send, range(2)))
        self.assertEqual(statuses, [200, 409])
        self.assertEqual(client.get(f"/games/{game_id}").json()["moves_used"], 20)

    def test_concurrent_hint_requests_can_only_use_one_move(self):
        _, token, client = self.signed_in()
        game_id = self.create_game(client)["id"]
        self.advance(client, game_id, 10)
        with ThreadPoolExecutor(max_workers=2) as pool:
            def send(_):
                with self.client(token, create_app(self.settings, enable_auth=True)) as concurrent_client:
                    return self.move(concurrent_client, game_id, "hint").status_code

            statuses = sorted(pool.map(send, range(2)))
        self.assertEqual(statuses, [200, 409])
        self.assertEqual(client.get(f"/games/{game_id}").json()["moves_used"], 11)

    def test_database_failure_rolls_back_game_and_idempotency_record(self):
        _, _, client = self.signed_in()
        game_id = self.create_game(client)["id"]
        submission = uuid4()

        def fail(*args):
            raise SQLAlchemyError("private rollback test marker")

        event.listen(TurnSubmission, "before_insert", fail)
        try:
            response = self.move(client, game_id, "guess", "elephant", submission)
        finally:
            event.remove(TurnSubmission, "before_insert", fail)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private rollback test marker", response.text)
        self.assertEqual(client.get(f"/games/{game_id}").json()["moves_used"], 0)
        with Session(self.engine) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(TurnSubmission).where(
                TurnSubmission.game_id == UUID(game_id)
            )), 0)
        self.assertEqual(self.move(client, game_id, "guess", "elephant", submission).json()["status"], "won")

    def test_statistics_with_and_without_completed_games(self):
        player_id, _, client = self.signed_in()
        self.create_game(client)
        empty = client.get("/profile/stats").json()
        self.assertEqual(empty, {
            "total_games_started": 1, "completed_games": 0, "unfinished_games": 1,
            "wins": 0, "losses": 0, "win_rate": 0.0, "average_winning_moves": None, "best_win_moves": None,
        })
        self.seed_result(player_id, "won", 3)
        self.seed_result(player_id, "won", 8)
        self.seed_result(player_id, "lost", 20)
        other, _ = self.player()
        self.seed_result(other, "won", 1)
        self.assertEqual(client.get("/profile/stats").json(), {
            "total_games_started": 4, "completed_games": 3, "unfinished_games": 1,
            "wins": 2, "losses": 1, "win_rate": 66.67, "average_winning_moves": 5.5, "best_win_moves": 3,
        })

    def leaderboard_entries(self, client):
        items = {}
        offset = 0
        while True:
            page = client.get("/leaderboard", params={"limit": 2, "offset": offset})
            self.assertEqual(page.status_code, 200, page.text)
            self.assert_public(page.json())
            for row in page.json()["items"]:
                items[UUID(row["player_id"])] = row
            if not page.json()["has_more"]:
                return items
            offset += 2

    def test_leaderboard_ordering_ties_zero_winners_pagination_and_player_rank(self):
        leader, _, client = self.signed_in()
        faster, _ = self.player()
        slower_a, _ = self.player()
        slower_b, _ = self.player()
        zero_a, _ = self.player()
        zero_b, _ = self.player()
        unfinished, _ = self.player()
        for player_id, status, used in (
            (leader, "won", 10), (leader, "won", 9), (faster, "won", 3), (slower_a, "won", 8),
            (slower_b, "won", 8), (zero_a, "lost", 20), (zero_b, "lost", 20), (unfinished, "playing", 0),
        ):
            self.seed_result(player_id, status, used)
        entries = self.leaderboard_entries(client)
        expected = [leader, faster, *sorted([slower_a, slower_b]), *sorted([zero_a, zero_b])]
        ranks = [entries[player]["rank"] for player in expected]
        self.assertEqual(ranks, sorted(ranks))
        self.assertNotIn(unfinished, entries)
        self.assertIsNone(entries[zero_a]["average_winning_moves"])
        self.assertIsNone(entries[zero_a]["best_win_moves"])
        outside_page = client.get("/leaderboard", params={"offset": max(row["rank"] for row in entries.values())}).json()
        self.assertEqual(outside_page["items"], [])
        self.assertEqual(outside_page["player_rank"], entries[leader]["rank"])

    def test_leaderboard_updates_after_win_loss_and_rename(self):
        player_id, _, client = self.signed_in()
        game_id = self.create_game(client)["id"]
        self.assertNotIn(player_id, self.leaderboard_entries(client))
        self.assertEqual(self.move(client, game_id, "guess", "elephant").json()["status"], "won")
        win = self.leaderboard_entries(client)[player_id]
        self.assertEqual((win["wins"], win["losses"], win["best_win_moves"]), (1, 0, 1))
        lost_game = self.create_game(client)["id"]
        self.advance(client, lost_game, 20)
        username = f"renamed_{uuid4().hex[:12]}"
        self.assertEqual(client.patch("/profile/username", json={"username": username}).status_code, 200)
        updated = self.leaderboard_entries(client)[player_id]
        self.assertEqual((updated["username"], updated["wins"], updated["losses"], updated["win_rate"]), (
            username, 1, 1, 50.0,
        ))
