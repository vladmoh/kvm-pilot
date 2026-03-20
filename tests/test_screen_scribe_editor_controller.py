from screen_scribe.editor_controller import EditorController


class FakeTypingEngine:
    def __init__(self):
        self.shortcuts = []
        self.sequences = []
        self.typed = []
        self.key_events = []
        self.kvmd_client = type(
            "MouseClient",
            (),
            {"send_mouse_relative": lambda self, dx, dy: None},
        )()

    def send_shortcut(self, keys, **kwargs):
        self.shortcuts.append(keys)
        return True

    def send_key_sequence(self, sequence, **kwargs):
        self.sequences.append(sequence)
        return True

    def type_text_chunked(self, text, **kwargs):
        self.typed.append(text)
        return True

    def press_key(self, key, **kwargs):
        self.key_events.append(("press", key))
        return True

    def release_key(self, key, **kwargs):
        self.key_events.append(("release", key))
        return True


def test_editor_controller_open_and_save():
    engine = FakeTypingEngine()
    controller = EditorController(engine)

    controller.open_new_file()
    controller.save_file("demo.py")

    assert engine.shortcuts[0] == ["ControlLeft", "KeyN"]
    assert engine.shortcuts[1] == ["ControlLeft", "KeyS"]
    assert engine.typed == ["demo.py"]


def test_editor_controller_select_with_shift():
    engine = FakeTypingEngine()
    controller = EditorController(engine)

    controller.select_with_shift("ArrowRight", 2)

    assert engine.key_events == [
        ("press", "ShiftLeft"),
        ("press", "ArrowRight"),
        ("release", "ArrowRight"),
        ("press", "ArrowRight"),
        ("release", "ArrowRight"),
        ("release", "ShiftLeft"),
    ]
