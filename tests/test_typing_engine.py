from kvm_pilot.typing_engine import TypingEngine


def test_type_text_sends_each_character_and_sleeps(monkeypatch):
    monkeypatch.setattr("kvm_pilot.typing_engine.random.uniform", lambda a, b: 0.0)

    engine = TypingEngine(chars_per_minute=100, random_delay_ratio=0.0)
    sent: list[str] = []
    slept: list[float] = []

    engine.type_text("abc", sent.append, slept.append)

    assert sent == ["a", "b", "c"]
    assert slept == [0.6, 0.6, 0.6]


def test_calculate_delay_applies_extra_pause_for_spaces_and_punctuation(monkeypatch):
    monkeypatch.setattr("kvm_pilot.typing_engine.random.uniform", lambda a, b: 0.0)
    engine = TypingEngine(
        chars_per_minute=120,
        random_delay_ratio=0.0,
        space_pause_multiplier=2.0,
        punctuation_pause_multiplier=3.0,
    )

    assert engine.calculate_delay("a") == 0.5
    assert engine.calculate_delay(" ") == 1.0
    assert engine.calculate_delay("!") == 1.5
