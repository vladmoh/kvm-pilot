from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Callable


@dataclass(slots=True)
class TypingEngine:
    chars_per_minute: int = 320
    random_delay_ratio: float = 0.2
    space_pause_multiplier: float = 2.0
    punctuation_pause_multiplier: float = 2.5

    def _base_delay(self) -> float:
        return 60.0 / self.chars_per_minute

    def calculate_delay(self, character: str) -> float:
        base = self._base_delay()
        jitter = random.uniform(-base * self.random_delay_ratio, base * self.random_delay_ratio)
        delay = max(0.0, base + jitter)
        if character == " ":
            return delay * self.space_pause_multiplier
        if character in {".", ",", ";", ":", "!", "?"}:
            return delay * self.punctuation_pause_multiplier
        return delay

    def type_text(
        self,
        text: str,
        send_text: Callable[[str], None],
        sleep_func: Callable[[float], None] | None = None,
    ) -> None:
        sleep = sleep_func or time.sleep
        for character in text:
            send_text(character)
            sleep(self.calculate_delay(character))
