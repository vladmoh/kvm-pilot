from __future__ import annotations

from dataclasses import dataclass

from .typing_engine import TypingEngine


@dataclass(slots=True)
class EditorController:
    typing_engine: TypingEngine
    focus_click_enabled: bool = False

    def open_new_file(self) -> None:
        self.typing_engine.send_shortcut(["ControlLeft", "KeyN"])

    def focus_editor(self) -> None:
        if self.focus_click_enabled:
            self.periodic_mouse_activity()

    def move_to_blank_area(self) -> None:
        self.typing_engine.send_shortcut(["ControlLeft", "End"])
        self.typing_engine.send_key_sequence(["Enter", "Enter"])

    def type_template(self, text: str) -> None:
        self.typing_engine.type_text_chunked(text)

    def save_file(self, filename: str | None = None) -> None:
        self.typing_engine.send_shortcut(["ControlLeft", "KeyS"])
        if filename:
            self.typing_engine.type_text_chunked(filename)
            self.typing_engine.send_key_sequence(["Enter"])

    def key_sequence(self, keys: list[str]) -> None:
        self.typing_engine.send_key_sequence(keys)

    def select_with_shift(self, direction: str, count: int) -> None:
        self.typing_engine.press_key("ShiftLeft")
        try:
            for _ in range(count):
                self.typing_engine.press_key(direction)
                self.typing_engine.release_key(direction)
        finally:
            self.typing_engine.release_key("ShiftLeft")

    def replace_selection(self, text: str) -> None:
        self.typing_engine.type_text_chunked(text)

    def copy_selection(self) -> None:
        self.typing_engine.send_shortcut(["ControlLeft", "KeyC"])

    def paste_clipboard(self) -> None:
        self.typing_engine.send_shortcut(["ControlLeft", "KeyV"])

    def periodic_mouse_activity(self) -> None:
        self.typing_engine.kvmd_client.send_mouse_relative(1, 0)
        self.typing_engine.kvmd_client.send_mouse_relative(-1, 0)
