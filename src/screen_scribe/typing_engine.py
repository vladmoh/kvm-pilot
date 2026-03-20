from __future__ import annotations

import logging
import random
import time
from dataclasses import dataclass, field
from typing import Callable

from .config import ScreenScribeSettings

LOGGER = logging.getLogger(__name__)
_MODIFIERS = {"ShiftLeft", "ShiftRight", "ControlLeft", "ControlRight", "AltLeft", "AltRight", "MetaLeft", "MetaRight"}
_SHIFT_CHARS = set("~!@#$%^&*()_+{}|:\"<>?")


@dataclass(slots=True)
class TypingEngine:
    kvmd_client: any
    settings: ScreenScribeSettings
    sleep_func: any = time.sleep
    random_func: any = random.random
    _pressed_modifiers: set[str] = field(default_factory=set)

    def type_text_chunked(self, text: str, *, stop_requested: Callable[[], bool] | None = None) -> bool:
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        lines = normalized.split("\n")
        for line_index, line in enumerate(lines):
            if self._stop_requested(stop_requested):
                return False
            has_newline = line_index < len(lines) - 1
            if not self._type_line(line, line_index, has_newline, stop_requested=stop_requested):
                return False
        return True

    def send_shortcut(self, keys: list[str], *, stop_requested: Callable[[], bool] | None = None) -> bool:
        if self._stop_requested(stop_requested):
            return False
        self.kvmd_client.send_shortcut(keys)
        return self._sleep_with_stop(self.settings.screen_scribe_post_action_delay_ms / 1000.0, stop_requested)

    def send_key_sequence(self, sequence: list[str], *, stop_requested: Callable[[], bool] | None = None) -> bool:
        try:
            for key in sequence:
                if self._stop_requested(stop_requested):
                    return False
                if not self.press_key(key, stop_requested=stop_requested):
                    return False
                if not self.release_key(key, stop_requested=stop_requested):
                    return False
        finally:
            self._release_all_modifiers()
        return True

    def press_key(self, key: str, *, stop_requested: Callable[[], bool] | None = None) -> bool:
        if self._stop_requested(stop_requested):
            return False
        self.kvmd_client.send_key(key, state=True, finish=False)
        if key in _MODIFIERS:
            self._pressed_modifiers.add(key)
        return self._sleep_with_stop(self.settings.screen_scribe_post_action_delay_ms / 1000.0, stop_requested)

    def release_key(self, key: str, *, stop_requested: Callable[[], bool] | None = None) -> bool:
        if self._stop_requested(stop_requested):
            return False
        self.kvmd_client.send_key(key, state=False, finish=False)
        self._pressed_modifiers.discard(key)
        return self._sleep_with_stop(self.settings.screen_scribe_post_action_delay_ms / 1000.0, stop_requested)

    def safe_reset(self) -> None:
        self._release_all_modifiers()
        self.kvmd_client.reset_hid()

    def _release_all_modifiers(self) -> None:
        while self._pressed_modifiers:
            modifier = self._pressed_modifiers.pop()
            self.kvmd_client.send_key(modifier, state=False, finish=False)

    def _type_line(
        self,
        line: str,
        line_index: int,
        has_newline: bool,
        *,
        stop_requested: Callable[[], bool] | None = None,
    ) -> bool:
        if not line:
            LOGGER.debug("typing_line_blank index=%s", line_index + 1)
        else:
            LOGGER.debug("typing_line index=%s repr=%r", line_index + 1, line)
        previous_character = ""
        for character in line:
            if self._stop_requested(stop_requested):
                return False
            self._print_text(character)
            character_delay = self._character_delay_seconds(character, previous_character)
            if not self._sleep_with_stop(character_delay, stop_requested):
                return False
            previous_character = character
        if has_newline:
            if self._stop_requested(stop_requested):
                return False
            LOGGER.debug("typing_line_newline index=%s", line_index + 1)
            self._print_text("\n")
            character_delay = self._character_delay_seconds("\n", previous_character)
            if not self._sleep_with_stop(character_delay, stop_requested):
                return False
        return True

    def _print_text(self, text: str) -> None:
        self.kvmd_client.print_text(
            text,
            keymap=self.settings.kvmd_keymap,
            limit=max(1, len(text)),
        )

    def _character_delay_seconds(self, character: str, previous_character: str = "") -> float:
        chars_per_word = 5
        base = 60.0 / (self.settings.screen_scribe_words_per_minute * chars_per_word)
        extra = self.settings.screen_scribe_typing_delay_ms / 1000.0
        jitter = 0.85 + (self.random_func() * 0.3)
        return max(0.0, ((base * self._character_weight(character, previous_character)) * jitter) + extra)

    def _character_weight(self, character: str, previous_character: str = "") -> float:
        if not character:
            return 1.0
        if character == "\n":
            return 1.1
        if character == " ":
            if previous_character == " ":
                return 0.75
            return 6.5
        if character.isalnum() and character.islower():
            return 0.75
        if character.isdigit():
            return 0.75
        if character.isalpha() and character.isupper():
            return 1.35
        if character in _SHIFT_CHARS:
            return 1.45
        return 1.0

    def _sleep_with_stop(self, seconds: float, stop_requested: Callable[[], bool] | None = None) -> bool:
        seconds = max(0.0, seconds)
        if stop_requested is None:
            if seconds:
                self.sleep_func(seconds)
            return True
        deadline = time.time() + max(0.0, seconds)
        while time.time() < deadline:
            if self._stop_requested(stop_requested):
                return False
            remaining = deadline - time.time()
            self.sleep_func(min(0.05, max(0.0, remaining)))
        return not self._stop_requested(stop_requested)

    @staticmethod
    def _stop_requested(stop_requested: Callable[[], bool] | None) -> bool:
        return bool(stop_requested and stop_requested())
