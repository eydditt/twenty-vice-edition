import unittest
from importlib import import_module
from unittest.mock import patch

import httpx
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from openai import APIConnectionError
from pydantic import ValidationError

import report
from meter import Meter
from twenty import rules
from twenty.games import Store, practice
from twenty.graph import build_graph
from twenty.models import Hint, Reply


def assert_useful_fallback_hint(test: unittest.TestCase, secret_id: str, hint: str) -> None:
    secret = rules.BY_ID[secret_id]
    test.assertEqual(hint, rules.fallback_hint(secret_id))
    test.assertEqual(Hint.model_validate({"hint": hint}).hint, hint)
    test.assertIn(hint.strip().rstrip(".").casefold(), {
        fact.strip().rstrip(".").casefold() for fact in secret["facts"]
    })
    test.assertFalse(rules.mentions_secret(secret_id, hint))
    test.assertNotIn(f" {rules.normal(secret['category'])} ", f" {rules.normal(hint)} ")


class GameTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(practice=True)
        self.game_id = self.store.create("elephant")

    def play(self, action, text=None):
        return self.store.play(self.game_id, {"action": action, "text": text})

    def play_wrong_guesses(self, count):
        for _ in range(count):
            self.play("guess", "Pikachu")

    def test_modules_import_and_graph_compiles(self):
        for name in (
            "meter", "report", "twenty.games", "twenty.graph",
            "twenty.llm", "twenty.models", "twenty.rules", "twenty.setting",
        ):
            with self.subTest(module=name):
                self.assertIsNotNone(import_module(name))
        self.assertTrue(callable(build_graph(InMemorySaver()).invoke))

    def test_reply_values(self):
        for answer in ("yes", "no", "sometimes", "unclear"):
            with self.subTest(answer=answer):
                self.assertEqual(Reply(answer=answer).answer, answer)
        with self.assertRaises(ValidationError):
            Reply.model_validate({"answer": "unsure"})

    def test_wrong_guess_then_correct_alias(self):
        self.assertEqual(self.play("guess", "a lion")["status"], "playing")
        view = self.play("guess", "  THE\tElephants! ")
        self.assertEqual((view["status"], view["answer"], view["used"]), ("won", "elephant", 2))

    def test_move_validation_and_input_length(self):
        for action, value in (
            ("ask", ""), ("ask", " a\x00 "), ("ask", "x" * 201), ("ask", None),
            ("guess", "\t\n"), ("guess", "x" * 201), ("guess", 12), ("unknown", "yes"),
        ):
            with self.subTest(action=action, value=value):
                with self.assertRaises(rules.BadMove):
                    self.play(action, value)
                self.assertEqual(self.store.view(self.game_id)["used"], 0)
        self.assertEqual(self.play("ask", " x\x00y ")["history"][0]["text"], "xy")
        self.assertEqual(self.play("ask", " x" + "y" * 199 + " ")["used"], 2)
        self.assertEqual(rules.clean_line(" is\tit\nbig?\x7f "), "is it big?")

    def test_moves_count_questions_guesses_and_hints_once(self):
        self.assertEqual(self.play("ask", "Is it an animal?")["used"], 1)
        self.play_wrong_guesses(9)
        view = self.play("hint")
        self.assertEqual(view["used"], 11)
        self.assertEqual(len(view["history"]), 22)

    def test_win_on_twentieth_move(self):
        self.play_wrong_guesses(19)
        view = self.play("guess", "elephant")
        self.assertEqual((view["status"], view["used"]), ("won", 20))
        self.assertEqual(len(view["history"]), 40)
        with self.assertRaises(rules.BadMove):
            self.play("ask", "Is it large?")

    def test_loss_on_twentieth_move_reveals_once(self):
        self.play_wrong_guesses(19)
        view = self.play("ask", "Is it large?")
        self.assertEqual((view["status"], view["used"], view["answer"]), ("lost", 20, "elephant"))
        self.assertEqual(view["history"][-1]["text"], "Out of questions. It was elephant.")
        with self.assertRaises(rules.BadMove):
            self.play("guess", "elephant")
        self.assertEqual(len(self.store.view(self.game_id)["history"]), 41)

    def test_hint_unlocks_at_ten_and_is_single_use(self):
        self.play_wrong_guesses(9)
        self.assertFalse(self.store.view(self.game_id)["hint_ready"])
        with self.assertRaises(rules.BadMove):
            self.play("hint")
        self.assertEqual(self.store.view(self.game_id)["used"], 9)
        self.assertTrue(self.play("guess", "Pikachu")["hint_ready"])
        view = self.play("hint")
        self.assertFalse(view["hint_ready"])
        assert_useful_fallback_hint(self, "elephant", view["history"][-1]["text"])
        with self.assertRaises(rules.BadMove):
            self.play("hint")
        self.assertEqual(self.store.view(self.game_id)["used"], 11)

    def test_active_views_hide_secret_and_generated_hint_is_checked(self):
        with patch("twenty.llm.ask", return_value='{"hint": "It inspired Dogecoin."}'):
            self.store = Store()
            self.game_id = self.store.create("doge")
            initial = self.store.view(self.game_id)
            self.play_wrong_guesses(10)
            view = self.play("hint")
        for active in (initial, view):
            self.assertNotIn("secret_id", active)
            self.assertIsNone(active["answer"])
            self.assertNotIn("doge", str(active).lower())
        self.assertEqual(view["history"][-1]["text"], rules.fallback_hint("doge"))
        self.assertTrue(rules.mentions_secret("pikachu", "It is Pika-chu."))
        self.assertTrue(rules.mentions_secret("donald_trump", "It is Donald J. Trump."))
        for secret_id in rules.BY_ID:
            with self.subTest(secret_id=secret_id):
                self.assertFalse(rules.mentions_secret(secret_id, rules.fallback_hint(secret_id)))

    def test_valid_model_replies_and_hints_are_used(self):
        self.store = Store()
        self.game_id = self.store.create("elephant")
        replies = ["invalid JSON", '{"answer":"sometimes"}', '{"hint":"  It has big ears.  "}']
        with patch("twenty.llm.ask", side_effect=replies):
            self.assertEqual(self.play("ask", "Does it get wet?")["history"][-1]["text"], "sometimes")
            self.play_wrong_guesses(9)
            self.assertEqual(self.play("hint")["history"][-1]["text"], "It has big ears.")

    def test_blank_and_failed_hints_fall_back(self):
        for reply in ('{"hint":"  "}', "invalid JSON"):
            with self.subTest(reply=reply), patch("twenty.llm.ask", return_value=reply):
                self.store = Store()
                self.game_id = self.store.create("elephant")
                self.play_wrong_guesses(10)
                assert_useful_fallback_hint(self, "elephant", self.play("hint")["history"][-1]["text"])

    def test_invalid_model_responses_become_unclear(self):
        self.store = Store()
        self.game_id = self.store.create("elephant")
        with patch("twenty.llm.ask", side_effect=["invalid JSON", '{"answer":"maybe"}']) as ask:
            view = self.play("ask", "Is it an animal?")
        self.assertEqual(ask.call_count, 2)
        self.assertEqual(view["history"][-1]["text"], "unclear")
        self.assertEqual(view["used"], 1)

    def test_model_connection_failure_becomes_unclear(self):
        self.store = Store()
        self.game_id = self.store.create("elephant")
        error = APIConnectionError(request=httpx.Request("POST", "https://example.test"))
        with patch("twenty.llm._get_llm") as get_model:
            get_model.return_value.invoke.side_effect = error
            self.assertEqual(self.play("ask", "Is it an animal?")["history"][-1]["text"], "unclear")

    def test_practice_store_and_cli_do_not_call_model_or_load_dotenv(self):
        with (
            patch("twenty.llm._get_llm", side_effect=AssertionError("Model accessed")),
            patch("twenty.setting.load_dotenv", side_effect=AssertionError("dotenv accessed")),
            patch("twenty.rules.pick_secret", return_value="elephant"),
            patch("builtins.input", side_effect=["ask Is it an animal?", "guess elephant"]),
            patch("builtins.print") as output,
        ):
            self.assertEqual(self.play("ask", "Is it an animal?")["history"][-1]["text"], "yes")
            self.assertEqual(self.play("ask", "Does it fly?")["history"][-1]["text"], "unclear")
            self.play_wrong_guesses(8)
            assert_useful_fallback_hint(self, "elephant", self.play("hint")["history"][-1]["text"])
            practice()
        output.assert_any_call("yes")
        output.assert_any_call("Congratulations! You have got it right!")


class BenchmarkTests(unittest.TestCase):
    def test_benchmark_counts_model_calls_and_tokens(self):
        test_meter = Meter()

        def model_reply(messages):
            content = '{"hint": "It is very big."}' if messages[-1].content == "Give a hint." else '{"answer": "yes"}'
            return AIMessage(
                content=content,
                usage_metadata={"input_tokens": 5, "output_tokens": 2, "total_tokens": 7},
            )

        with (
            patch("twenty.llm._get_llm") as get_model,
            patch("twenty.llm.meter", test_meter),
            patch("report.meter", test_meter),
        ):
            get_model.return_value.invoke.side_effect = model_reply
            run = report.play_game(Store(), "elephant")
        price = {"input": 1.0, "output": 2.0}
        summary = report.summarize([run], price)
        self.assertEqual((run.status, len(run.moves), len(run.calls)), ("won", 20, 19))
        self.assertEqual(summary["input_tokens"], 95)
        self.assertEqual(summary["output_tokens"], 38)
        self.assertIn("19.0", report.render(summary, price, "test-model"))

    def test_benchmark_renders_without_model_measurements(self):
        run = report.play_game(Store(practice=True), "elephant")
        summary = report.summarize([run], None)
        self.assertEqual(run.status, "won")
        self.assertIn("| Model call | n/a | n/a | n/a | n/a |", report.render(summary, None, "practice"))


if __name__ == "__main__":
    unittest.main()
