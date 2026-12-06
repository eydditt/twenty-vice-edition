
import argparse
import csv
import math
import os
import statistics
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from meter import Call, meter
from twenty import llm, rules
from twenty.games import Store
from twenty.setting import ROOT, openai_settings

QUESTIONS = [
    "Is it alive?",
    "Is it bigger than a person?",
    "Can you hold it in one hand?",
    "Is it made by people?",
    "Can you eat it?",
    "Is it found indoors?",
    "Does it have legs?",
    "Is it used for fun?",
    "Is it older than 100 years?",
    "Is it found in many countries?",
    "Is it heavier than a bicycle?",
    "Is it usually one colour?",
    "Does it make a sound?",
    "Can it move by itself?",
    "Is it found in nature?",
    "Is it something you can buy?",
    "Is it round?",
    "Does it need electricity?",
]
BEFORE_HINT = 10
MAX_INPUT = 4096
MAX_OUTPUT = 512
MODEL = "gpt-6-luna"
PRICE = {"input": Decimal("0.10"), "output": Decimal("0.50")}
PER_REQUEST = (MAX_INPUT * PRICE["input"] + MAX_OUTPUT * PRICE["output"]) / 1_000_000


class BudgetExceeded(RuntimeError):
    pass


@dataclass
class Budget:
    client: object
    requests: int
    dollars: Decimal
    sent: int = 0
    unreadable: int = 0

    def reserve(self, system: str, user: str) -> None:
        estimated_input_bound = len(system.encode("utf-8")) + len(user.encode("utf-8")) + 256
        if estimated_input_bound > MAX_INPUT:
            raise BudgetExceeded("The benchmark prompt exceeded the reserved input bound.")
        if self.sent >= self.requests or PER_REQUEST * (self.sent + 1) > self.dollars:
            raise BudgetExceeded("The approved request or spending budget was reached.")
        self.sent += 1


@dataclass
class Move:
    action: str
    seconds: float
    calls: list[Call]
    unreadable: int = 0

    @property
    def has_valid_model_reply(self) -> bool:
        return len(self.calls) > self.unreadable + sum(call.failed for call in self.calls)


@dataclass
class Run:
    secret: str
    status: str
    moves: list[Move]
    wall_seconds: float

    @property
    def calls(self) -> list[Call]:
        return [call for move in self.moves for call in move.calls]

    @property
    def seconds(self) -> float:
        return self.wall_seconds

    @property
    def complete(self) -> bool:
        return self.status == "won" and len(self.moves) == 20 and all(
            move.has_valid_model_reply for move in self.moves if move.action != "guess"
        )


def script(secret_name: str) -> list[dict]:
    asks = [{"action": "ask", "text": text} for text in QUESTIONS]
    return asks[:BEFORE_HINT] + [{"action": "hint"}] + asks[BEFORE_HINT:] + [{"action": "guess", "text": secret_name}]


def play_game(store: Store, secret_id: str) -> Run:
    game_started = time.perf_counter()
    game_id = store.create(secret_id)
    budget = llm.benchmark.get()
    moves = []
    view: dict = {}
    for turn in script(rules.BY_ID[secret_id]["name"]):
        first = len(meter.calls)
        failures = budget.unreadable if budget else 0
        started = time.perf_counter()
        view = store.play(game_id, turn)
        moves.append(Move(
            turn["action"], time.perf_counter() - started, meter.calls[first:],
            budget.unreadable - failures if budget else 0,
        ))
    return Run(secret_id, view["status"], moves, time.perf_counter() - game_started)


def token_total(calls: list[Call], field: str) -> int:
    return sum(getattr(call, field) or 0 for call in calls)


def cost(calls: list[Call], price: dict | None) -> float | None:
    if price is None or any(not call.known_usage for call in calls):
        return None
    return (token_total(calls, "input_tokens") * float(price["input"])
            + token_total(calls, "output_tokens") * float(price["output"])) / 1_000_000


def spread(values: list[float]) -> dict | None:
    if not values:
        return None
    ordered = sorted(values)
    return {
        "average": statistics.mean(values), "p50": ordered[math.ceil(len(ordered) / 2) - 1],
        "p95": ordered[math.ceil(len(ordered) * .95) - 1], "max": ordered[-1],
    }


def summarize(runs: list[Run], price: dict | None) -> dict:
    calls = [call for run in runs for call in run.calls]
    model_moves = [move for run in runs for move in run.moves if move.calls]
    costs = [amount for run in runs if (amount := cost(run.calls, price)) is not None]
    return {
        "games": len(runs),
        "won": sum(run.status == "won" for run in runs),
        "complete": sum(run.complete for run in runs),
        "game_seconds": spread([run.seconds for run in runs]),
        "question_seconds": spread([move.seconds for move in model_moves if move.action == "ask"]),
        "move_seconds": spread([move.seconds for move in model_moves]),
        "call_seconds": spread([call.seconds for call in calls]),
        "calls_per_game": len(calls) / len(runs),
        "retries": sum(max(len(move.calls) - 1, 0) for move in model_moves),
        "failed": sum(call.failed for call in calls),
        "unreadable": sum(move.unreadable for move in model_moves),
        "unknown": sum(not call.known_usage for call in calls),
        "input_tokens": token_total(calls, "input_tokens") / len(runs),
        "output_tokens": token_total(calls, "output_tokens") / len(runs),
        "game_cost": spread(costs),
        "priced_games": len(costs),
        "total_cost": sum(costs) if costs else None,
    }


def money(value: float | None) -> str:
    return "n/a" if value is None else "$" + format(value, ".6f")


def render(summary: dict, price: dict | None, model: str) -> str:
    rows = [("Game (20 moves)", "game_seconds"), ("Question", "question_seconds"),
            ("Model move", "move_seconds"), ("Model call", "call_seconds")]
    lines = [
        "# TWENTY: Vice Edition cost and speed report", "",
        f"Model {model}. Games played: {summary['games']}. Wins: {summary['won']}. "
        f"Games with 19 validated model moves: {summary['complete']}.",
        "Each game is 18 questions, one hint and a final correct guess.", "",
        "## Latency (seconds)", "", "| What | Average | Median | 95th percentile | Slowest |",
        "|---|---|---|---|---|",
    ]
    for label, key in rows:
        item = summary[key]
        columns = ["n/a"] * 4 if item is None else [f"{item[field]:.2f}" for field in ("average", "p50", "p95", "max")]
        lines.append("| " + " | ".join([label, *columns]) + " |")
    lines += [
        "", "## Tokens and requests", "",
        f"- Average requests per game: {summary['calls_per_game']:.1f}",
        f"- Average reported input tokens per game: {summary['input_tokens']:.0f}",
        f"- Average reported output tokens per game: {summary['output_tokens']:.0f}",
        f"- Parsing retries: {summary['retries']}. Unreadable replies: {summary['unreadable']}.",
        f"- Failed requests: {summary['failed']}. Requests with unknown usage: {summary['unknown']}.",
        "", "## Cost (USD)", "",
    ]
    item = summary["game_cost"]
    if price is None or item is None:
        lines.append("No complete usage data for a priced game.")
    else:
        lines += [
            f"Per million tokens: {money(price['input'])} input, {money(price['output'])} output. "
            "Input is charged at the uncached rate for this estimate.",
            "", "| Games priced | Average | Median | 95th percentile | Most expensive |",
            "|---|---|---|---|---|",
            "| " + " | ".join([str(summary["priced_games"]), *(money(item[field]) for field in ("average", "p50", "p95", "max"))]) + " |",
            "", f"Cost for the priced games: {money(summary['total_cost'])}.",
        ]
    return "\n".join(lines) + "\n"


def write_csv(path, runs: list[Run], price: dict | None) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow([
            "game", "secret", "status", "moves", "complete", "requests", "retries", "unreadable", "failed",
            "unknown_usage", "reported_input_tokens", "reported_output_tokens", "game_seconds",
            "avg_question_seconds", "avg_model_move_seconds", "avg_model_call_seconds", "cost_usd",
        ])
        for number, run in enumerate(runs, 1):
            calls = run.calls
            spent = cost(calls, price)
            moves = [move for move in run.moves if move.calls]
            question_times = [move.seconds for move in moves if move.action == "ask"]
            writer.writerow([
                number, run.secret, run.status, len(run.moves), run.complete, len(calls),
                sum(len(move.calls) - 1 for move in moves), sum(move.unreadable for move in moves),
                sum(call.failed for call in calls), sum(not call.known_usage for call in calls),
                token_total(calls, "input_tokens"), token_total(calls, "output_tokens"), f"{run.seconds:.4f}",
                statistics.mean(question_times) if question_times else "",
                statistics.mean(move.seconds for move in moves) if moves else "",
                statistics.mean(call.seconds for call in calls) if calls else "",
                "" if spent is None else f"{spent:.8f}",
            ])


def write_estimate(path, summary, stamp):
    game_cost = summary["game_cost"]
    average = game_cost["average"] if game_cost and summary["priced_games"] == summary["games"] else None
    question = summary["question_seconds"]
    path.write_text(
        f"# Cost and latency estimate\n\n"
        f"Run {stamp}. Model {MODEL}. {summary['complete']} complete AI games. "
        "Standard short-context prices per million tokens were $0.10 input and $0.50 output. "
        "[OpenAI model pricing](https://developers.openai.com/api/docs/models/gpt-6-luna)\n\n"
        f"Questions took {question['average']:.2f} seconds on average and {question['p95']:.2f} seconds at the "
        "95th percentile. That is the wait after pressing Ask, including any parsing retry.\n\n"
        f"Average price per game was {money(average)}. At the same rate, 100 games would cost "
        f"{money(100 * average if average is not None else None)} and 1,000 games would cost "
        f"{money(1000 * average if average is not None else None)}. Traffic, caching and reasoning can affect charges.\n\n"
        "Shorter host prompts would reduce input tokens on each question and may improve latency. "
        "I would rerun the same questions and check response quality before changing the prompt.\n",
        encoding="utf-8", newline="\n",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m report")
    parser.add_argument("--runs", type=int, default=20, choices=range(1, 101), metavar="1-100")
    parser.add_argument("--max-requests", type=int, required=True)
    parser.add_argument("--max-usd", type=Decimal, required=True)
    approval = parser.add_mutually_exclusive_group(required=True)
    approval.add_argument("--plan", action="store_true")
    approval.add_argument("--approve-paid", action="store_true")
    parser.add_argument("--write-submission", action="store_true")
    options = parser.parse_args(argv)
    minimum = options.runs * 19
    bound = options.max_requests * PER_REQUEST
    if not minimum <= options.max_requests <= minimum * 2 or not options.max_usd.is_finite() or bound > options.max_usd:
        parser.error("Request allowance must cover 19–38 calls per game and fit the approved dollar cap.")
    print(f"{options.runs} games with {MODEL}: {minimum} planned requests; at most {options.max_requests}.")
    print(f"Conservative exposure at current standard rates: {money(bound)} before applicable taxes.")
    if options.plan:
        return 0
    for name in ("LANGCHAIN_TRACING_V2", "LANGCHAIN_TRACING", "LANGSMITH_TRACING", "LANGSMITH_TRACING_V2"):
        os.environ[name] = "false"
    try:
        settings = openai_settings()
        if settings["model"] != MODEL:
            raise ValueError
        client = llm._build_llm(**settings, limit=MAX_OUTPUT, official=True)
    except (RuntimeError, ValueError):
        print(f"Configure the API key and {MODEL} before running the benchmark.")
        return 1
    budget = Budget(client, options.max_requests, options.max_usd)
    context = llm.benchmark.set(budget)
    started = datetime.now(UTC)
    runs: list[Run] = []
    try:
        store = Store()
        for number in range(options.runs):
            secret = rules.SECRETS[number % len(rules.SECRETS)]["id"]
            runs.append(play_game(store, secret))
            print(f"Game {number + 1}/{options.runs}: {len(runs[-1].calls)} requests, {runs[-1].seconds:.2f}s.")
    except BudgetExceeded as error:
        print(str(error))
    except KeyboardInterrupt:
        print("Benchmark interrupted.")
    except Exception:
        print("Benchmark stopped after an unexpected error. No error payload was logged.")
    finally:
        llm.benchmark.reset(context)
    if not runs:
        return 1
    summary = summarize(runs, PRICE)
    text = render(summary, PRICE, MODEL)
    completed_requests = sum(len(run.calls) for run in runs)
    text += f"\nStarted {started.isoformat()}. {budget.sent} requests reserved, with {budget.sent - completed_requests} outside full games.\n"
    print(text)
    stamp = started.strftime("%Y%m%d_%H%M%S")
    folder = ROOT / "reports"
    folder.mkdir(exist_ok=True)
    (folder / f"cost_report_{stamp}.md").write_text(text, encoding="utf-8", newline="\n")
    write_csv(folder / f"cost_report_{stamp}.csv", runs, PRICE)
    complete = summary["complete"] == options.runs and summary["priced_games"] == options.runs
    if complete and options.runs >= 20 and options.write_submission:
        destination = ROOT / "submission"
        destination.mkdir(exist_ok=True)
        (destination / "cost_report.md").write_text(text, encoding="utf-8", newline="\n")
        write_csv(destination / "cost_report.csv", runs, PRICE)
        write_estimate(destination / "estimate.md", summary, started.isoformat())
    return 0 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
