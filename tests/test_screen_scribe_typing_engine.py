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


def test_typing_engine_types_one_character_at_a_time_and_normalizes_line_endings():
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

    assert [call[0] for call in client.print_calls] == ["a", "\n", "b", "c", "d"]
    assert [call[2] for call in client.print_calls] == [1, 1, 1, 1, 1]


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


def test_typing_engine_uses_character_based_delay():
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

    assert [call[0] for call in client.print_calls] == list("hello world")
    assert len(slept) == len("hello world")
    assert slept[0] == pytest.approx(0.175, abs=0.001)


def test_typing_engine_slows_uppercase_and_shift_characters_more_than_lowercase():
    client = FakeClient()
    slept = []
    engine = TypingEngine(
        kvmd_client=client,
        settings=ScreenScribeSettings(
            screen_scribe_typing_delay_ms=0,
            screen_scribe_words_per_minute=60,
        ),
        sleep_func=slept.append,
        random_func=lambda: 0.5,
    )

    engine.type_text_chunked("aA!")

    assert slept[0] == pytest.approx(0.15, abs=0.001)
    assert slept[1] == pytest.approx(0.27, abs=0.001)
    assert slept[2] == pytest.approx(0.29, abs=0.001)


def test_typing_engine_adds_much_longer_pause_for_spaces():
    client = FakeClient()
    slept = []
    engine = TypingEngine(
        kvmd_client=client,
        settings=ScreenScribeSettings(
            screen_scribe_typing_delay_ms=0,
            screen_scribe_words_per_minute=60,
        ),
        sleep_func=slept.append,
        random_func=lambda: 0.5,
    )

    engine.type_text_chunked("a b")

    assert slept[0] == pytest.approx(0.15, abs=0.001)
    assert slept[1] == pytest.approx(1.3, abs=0.001)
    assert slept[2] == pytest.approx(0.15, abs=0.001)


def test_typing_engine_only_slows_the_first_space_in_a_run():
    client = FakeClient()
    slept = []
    engine = TypingEngine(
        kvmd_client=client,
        settings=ScreenScribeSettings(
            screen_scribe_typing_delay_ms=0,
            screen_scribe_words_per_minute=60,
        ),
        sleep_func=slept.append,
        random_func=lambda: 0.5,
    )

    engine.type_text_chunked("a  b")

    assert slept[0] == pytest.approx(0.15, abs=0.001)
    assert slept[1] == pytest.approx(1.3, abs=0.001)
    assert slept[2] == pytest.approx(0.15, abs=0.001)
    assert slept[3] == pytest.approx(0.15, abs=0.001)


def test_typing_engine_types_symbols_as_individual_characters():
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

    assert [call[0] for call in client.print_calls] == list("None -> ok()")


def test_typing_engine_large_template_uses_deterministic_character_pacing():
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

    assert len(template) >= 10_000
    assert len(client.print_calls) == len(template.replace("\r\n", "\n").replace("\r", "\n"))
    assert min(slept) >= 0.1155
    assert max(slept) > min(slept)
