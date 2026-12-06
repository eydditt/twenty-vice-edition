import os
import re
import unittest
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import delete
from sqlalchemy.orm import Session

from backend.config import load_database_settings
from backend.database import database_engine, verify_database_target
from backend.models import Game, TurnSubmission, User
from backend.services.gameplay import GameService, public_game
from twenty import rules
from twenty.graph import build_graph


class PracticeModeTests(unittest.TestCase):
    def assert_answers(self, samples):
        for secret_id, question, expected in samples:
            with self.subTest(secret=secret_id, question=question):
                self.assertEqual(rules.practice_answer(secret_id, question), expected)

    def test_category_questions_cover_all_eight_categories(self):
        self.assert_answers([
            ("elephant", "Are they animals?", "yes"),
            ("albert_einstein", "Was he a public figure?", "yes"),
            ("doge", "Is it an internet meme?", "yes"),
            ("naruto", "Is he a fictional character?", "yes"),
            ("durian", "Is it edible?", "yes"),
            ("smartphone", "Is it an object?", "yes"),
            ("eiffel_tower", "Is it a location?", "yes"),
            ("minecraft", "Is it a video game?", "yes"),
        ])

    def test_synonyms_and_equivalent_phrases(self):
        self.assert_answers([
            ("elephant", "Is it huge?", "yes"),
            ("elephant", "Is it gray?", "yes"),
            ("elephant", "Is it land-dwelling?", "yes"),
            ("smartphone", "Can it go online?", "yes"),
            ("smartphone", "Can it make telephone calls?", "yes"),
            ("umbrella", "Can it keep you dry?", "yes"),
            ("eiffel_tower", "Is it situated in Paris?", "yes"),
            ("pac_man", "Does it come from Japan?", "yes"),
            ("tiger", "Is it a cat?", "yes"),
        ])

    def test_verb_forms_and_singular_plural_variations(self):
        self.assert_answers([
            ("elephant", "Does it live on land?", "yes"),
            ("elephant", "Does it reside on land?", "yes"),
            ("elephant", "Does it have a trunk?", "yes"),
            ("elephant", "Does it have 4 legs?", "yes"),
            ("penguin", "Does it lay an egg?", "yes"),
            ("penguin", "Can it swim?", "yes"),
            ("albert_einstein", "Was he born in Germany?", "yes"),
            ("minecraft", "Can players craft items?", "yes"),
            ("minecraft", "Can players build structures?", "yes"),
        ])

    def test_negation_and_explicit_contradictions(self):
        self.assert_answers([
            ("elephant", "Does it have two legs?", "no"),
            ("elephant", "Doesn't it have two legs?", "yes"),
            ("elephant", "Is it not an animal?", "no"),
            ("elephant", "Is it a vehicle?", "no"),
            ("penguin", "Can it fly?", "no"),
            ("penguin", "Can’t it fly?", "yes"),
            ("batman", "Does he have innate superhuman powers?", "no"),
            ("batman", "Doesn't he have innate superhuman powers?", "yes"),
            ("batman", "Is he a real person?", "no"),
            ("sushi", "Does it always contain raw fish?", "no"),
            ("sushi", "Does it not always contain raw fish?", "yes"),
            ("sushi", "Does it always not contain raw fish?", "unclear"),
        ])

    def test_qualified_facts_support_sometimes_and_possibility(self):
        self.assert_answers([
            ("nasi_lemak", "Is it wrapped in banana leaves?", "sometimes"),
            ("nasi_lemak", "Is it not wrapped in a banana leaf?", "sometimes"),
            ("nasi_lemak", "Can it be wrapped in a banana leaf?", "yes"),
            ("sushi", "Does it contain fish?", "sometimes"),
            ("sushi", "Can it contain fish?", "yes"),
            ("smartphone", "Does it have a camera?", "sometimes"),
            ("pizza", "Does it have meat toppings?", "sometimes"),
        ])

    def test_unsupported_open_ended_and_ambiguous_questions_stay_unclear(self):
        self.assert_answers([
            ("elephant", "Can it fly?", "unclear"),
            ("elephant", "What color is it?", "unclear"),
            ("elephant", "Where does it live?", "unclear"),
            ("elephant", "Does it walk on land?", "unclear"),
            ("elephant", "Does it eat meat?", "unclear"),
            ("elephant", "Is it big and does it live on land?", "unclear"),
            ("eiffel_tower", "Does it live in Paris?", "unclear"),
            ("minecraft", "Can it craft items?", "unclear"),
            ("sushi", "Does it contain raw fish?", "unclear"),
            ("sushi", "Does it always contain fish?", "unclear"),
        ])

    def test_conflicting_catalog_facts_do_not_pick_a_side(self):
        contradiction = {"category": "animal", "facts": ["It can fly", "It cannot fly"]}
        with patch.dict(rules.BY_ID, {"contradiction": contradiction}):
            self.assertEqual(rules.practice_answer("contradiction", "Can it fly?"), "unclear")

    def test_safe_non_category_fallbacks_across_all_forty_secrets(self):
        self.assertEqual(len(rules.SECRETS), 40)
        changed_from_first = 0
        for secret in rules.SECRETS:
            with self.subTest(secret=secret["id"]):
                hint = rules.fallback_hint(secret["id"])
                self.assertFalse(rules.mentions_secret(secret["id"], hint))
                self.assertNotRegex(
                    rules.normal(hint), rf"\b{re.escape(rules.normal(secret['category']))}\b"
                )
                self.assertIn(hint.casefold().rstrip("."), [fact.casefold() for fact in secret["facts"]])
                self.assertEqual(hint, rules.fallback_hint(secret["id"]))
                changed_from_first += hint.casefold().rstrip(".") != secret["facts"][0].casefold()
        self.assertGreater(changed_from_first, 0)

    def test_graph_uses_practice_answers_and_hints_without_model_calls(self):
        graph = build_graph(None)
        state = {"secret_id": "penguin", "practice": True, "used": 9, "history": [], "status": "playing"}
        with patch("twenty.graph.ask_json", side_effect=AssertionError("Unexpected model call")):
            asked = graph.invoke({**state, "turn": {"action": "ask", "text": "Can it fly?"}})
            hinted = graph.invoke({**asked, "turn": {"action": "hint"}})
        self.assertEqual((asked["used"], asked["history"][-1]["text"]), (10, "no"))
        self.assertEqual(hinted["used"], 11)
        self.assertTrue(hinted["hinted"])
        self.assertEqual(hinted["history"][-1]["text"], rules.fallback_hint("penguin"))


@unittest.skipUnless(os.environ.get("RUN_POSTGRES_TESTS") == "1", "Enable the dedicated PostgreSQL test database.")
class SavedPracticeGameTests(unittest.TestCase):
    def test_existing_snapshot_keeps_old_history_and_uses_new_matching(self):
        settings = load_database_settings("test")
        self.assertEqual(settings.database, "twenty_questions_test")
        engine = database_engine(settings)
        self.addCleanup(engine.dispose)
        with engine.connect() as connection:
            verify_database_target(connection, settings)

        old_history = [{"who": "you", "text": "hint"}, {"who": "host", "text": "It is an animal."}]
        tag = uuid4().hex
        with Session(engine) as session, session.begin():
            user = User(email=f"practice-{tag}@example.com", username=f"practice_{tag}", password_hash="fixture")
            session.add(user)
            session.flush()
            game = Game(user_id=user.id, moves_used=11, status="playing", state={
                "secret_id": "elephant", "used": 11, "hinted": True,
                "history": old_history, "status": "playing", "practice": True,
            })
            session.add(game)
            session.flush()
            player_id, game_id = user.id, game.id
        self.addCleanup(self.remove_fixture, engine, player_id, game_id)

        with Session(engine, expire_on_commit=False) as session:
            saved = public_game(session.get(Game, game_id))
            self.assertEqual(saved.moves_used, 11)
            self.assertTrue(saved.hint_used)
            self.assertIsNone(saved.answer)
            with patch("twenty.graph.ask_json", side_effect=AssertionError("Unexpected model call")):
                result = GameService().play(session, player_id, game_id, uuid4(), "ask", "Does it live on land?")
        self.assertEqual(result.moves_used, 12)
        self.assertFalse(result.hint_available)
        self.assertEqual([line.model_dump() for line in result.history[:2]], old_history)
        with Session(engine) as session:
            self.assertEqual(session.get(Game, game_id).state["history"][-1]["text"], "yes")

    def remove_fixture(self, engine, player_id, game_id):
        with Session(engine) as session, session.begin():
            session.execute(delete(TurnSubmission).where(TurnSubmission.game_id == game_id))
            session.execute(delete(Game).where(Game.id == game_id))
            session.execute(delete(User).where(User.id == player_id))
