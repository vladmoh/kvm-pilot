from __future__ import annotations

import logging
import random
import time
from dataclasses import dataclass, field

from .config import ScreenScribeSettings

LOGGER = logging.getLogger(__name__)
_MODIFIERS = {"ShiftLeft", "ShiftRight", "ControlLeft", "ControlRight", "AltLeft", "AltRight", "MetaLeft", "MetaRight"}


@dataclass(slots=True)
class TypingEngine:
    kvmd_client: any
    settings: ScreenScribeSettings
    sleep_func: any = time.sleep
    random_func: any = random.random
    _pressed_modifiers: set[str] = field(default_factory=set)

    def type_text_chunked(self, text: str) -> None:
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        lines = normalized.split("\n")
        for line_index, line in enumerate(lines):
            has_newline = line_index < len(lines) - 1
            self._type_line(line, line_index, has_newline)
            line_delay = self._line_delay_seconds(line, has_newline)
            if line_delay:
                self.sleep_func(line_delay)

    def send_shortcut(self, keys: list[str]) -> None:
        self.kvmd_client.send_shortcut(keys)
        self.sleep_func(self.settings.screen_scribe_post_action_delay_ms / 1000.0)

    def send_key_sequence(self, sequence: list[str]) -> None:
        try:
            for key in sequence:
                self.press_key(key)
                self.release_key(key)
        finally:
            self._release_all_modifiers()

    def press_key(self, key: str) -> None:
        self.kvmd_client.send_key(key, state=True, finish=False)
        if key in _MODIFIERS:
            self._pressed_modifiers.add(key)
        self.sleep_func(self.settings.screen_scribe_post_action_delay_ms / 1000.0)

    def release_key(self, key: str) -> None:
        self.kvmd_client.send_key(key, state=False, finish=False)
        self._pressed_modifiers.discard(key)
        self.sleep_func(self.settings.screen_scribe_post_action_delay_ms / 1000.0)

    def safe_reset(self) -> None:
        self._release_all_modifiers()
        self.kvmd_client.reset_hid()

    def _release_all_modifiers(self) -> None:
        while self._pressed_modifiers:
            modifier = self._pressed_modifiers.pop()
            self.kvmd_client.send_key(modifier, state=False, finish=False)

    def _type_line(self, line: str, line_index: int, has_newline: bool) -> None:
        segments = self._split_line_into_segments(line)
        if not segments:
            LOGGER.debug("typing_line_blank index=%s", line_index + 1)
        for segment_index, segment in enumerate(segments, start=1):
            LOGGER.debug(
                "typing_segment line=%s segment=%s/%s repr=%r",
                line_index + 1,
                segment_index,
                len(segments),
                segment,
            )
            self._print_text(segment)
        if has_newline:
            LOGGER.debug("typing_segment line=%s segment=newline repr=%r", line_index + 1, "\n")
            self._print_text("\n")

    def _print_text(self, text: str) -> None:
        self.kvmd_client.print_text(
            text,
            keymap=self.settings.kvmd_keymap,
            limit=max(1, len(text)),
        )

    def _split_line_into_segments(self, line: str) -> list[str]:
        if not line:
            return []
        max_chars = max(1, self.settings.screen_scribe_max_chars_per_print_call)
        return [line[index:index + max_chars] for index in range(0, len(line), max_chars)]

    def _line_delay_seconds(self, line: str, has_newline: bool) -> float:
        words = len([word for word in line.strip().split() if word])
        if words == 0:
            return 0.0
        base = (words * 60.0) / self.settings.screen_scribe_words_per_minute
        jitter = (self.random_func() - 0.5) * 0.08
        transport_compensation = self._line_print_call_count(line, has_newline) * 0.10
        return max(0.0, base + jitter - transport_compensation - 0.002)

    def _line_print_call_count(self, line: str, has_newline: bool) -> int:
        count = len(self._split_line_into_segments(line))
        if has_newline:
            count += 1
        return count
