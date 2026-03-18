from pathlib import Path
import pytest

from screen_scribe.config import ScreenScribeSettings
from screen_scribe.typing_engine import TypingEngine


class FakeClient:
    def __init__(self):
        self.print_calls = []
        self.key_calls = []
        self.reset_called = False

    def print_text(self, text, keymap=None, limit=None, slow=False, delay=None):
        self.print_calls.append((text, keymap, limit, slow, delay))

    def send_key(self, key, state=None, finish=False):
        self.key_calls.append((key, state, finish))

    def reset_hid(self):
        self.reset_called = True


def test_typing_engine_uses_hybrid_segments_and_normalizes_line_endings():
    client = FakeClient()
    engine = TypingEngine(
        kvmd_client=client,
        settings=ScreenScribeSettings(
            screen_scribe_max_chars_per_print_call=4,
            screen_scribe_typing_delay_ms=0,
        ),
        sleep_func=lambda _: None,
        random_func=lambda: 0.5,
    )

    engine.type_text_chunked("a\r\nbcd")

    assert [call[0] for call in client.print_calls] == ["a", "\n", "bcd"]
    assert [call[2] for call in client.print_calls] == [1, 1, 3]


def test_typing_engine_releases_modifiers_on_reset():
    client = FakeClient()
    engine = TypingEngine(
        kvmd_client=client,
        settings=ScreenScribeSettings(screen_scribe_post_action_delay_ms=0),
        sleep_func=lambda _: None,
    )

    engine.press_key("ShiftLeft")
    engine.safe_reset()

    assert ("ShiftLeft", False, False) in client.key_calls
    assert client.reset_called is True


def test_typing_engine_uses_word_based_delay():
    client = FakeClient()
    slept = []
    engine = TypingEngine(
        kvmd_client=client,
        settings=ScreenScribeSettings(
            screen_scribe_typing_delay_ms=25,
            screen_scribe_words_per_minute=60,
        ),
        sleep_func=slept.append,
        random_func=lambda: 0.5,
    )

    engine.type_text_chunked("hello world")

    assert [call[0] for call in client.print_calls] == ["hello world"]
    assert len(slept) == 1
    assert slept[0] == pytest.approx(1.898, abs=0.02)


def test_typing_engine_chunks_long_lines_without_symbol_splitting():
    client = FakeClient()
    engine = TypingEngine(
        kvmd_client=client,
        settings=ScreenScribeSettings(
            screen_scribe_max_chars_per_print_call=8,
            screen_scribe_typing_delay_ms=0,
        ),
        sleep_func=lambda _: None,
        random_func=lambda: 0.5,
    )

    engine.type_text_chunked("None -> ok()")

    assert [call[0] for call in client.print_calls] == ["None -> ", "ok()"]


def test_typing_engine_large_template_meets_80_wpm_target():
    client = FakeClient()
    slept = []
    template = Path("input/benchmark_large_template.py").read_text(encoding="utf-8")
    engine = TypingEngine(
        kvmd_client=client,
        settings=ScreenScribeSettings(
            screen_scribe_typing_delay_ms=4,
            screen_scribe_words_per_minute=80,
            screen_scribe_max_chars_per_print_call=64,
        ),
        sleep_func=slept.append,
        random_func=lambda: 0.5,
    )

    engine.type_text_chunked(template)

    total_minutes = sum(slept) / 60.0
    word_count = len(template.split())
    achieved_wpm = word_count / total_minutes if total_minutes else 0.0

    assert len(template) >= 10_000
    assert achieved_wpm >= 80.0
