
import threading
from dataclasses import dataclass


@dataclass(frozen=True)
class Call:
    seconds: float
    input_tokens: int | None
    output_tokens: int | None
    failed: bool = False

    @property
    def known_usage(self) -> bool:
        return self.input_tokens is not None and self.output_tokens is not None


class Meter:
    def __init__(self):
        self.calls: list[Call] = []
        self.lock = threading.Lock()

    def record(self, seconds: float, input_tokens: int | None, output_tokens: int | None, *, failed=False) -> None:
        with self.lock:
            self.calls.append(Call(seconds, input_tokens, output_tokens, failed))


meter = Meter()
