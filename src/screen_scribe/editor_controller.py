from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .typing_engine import TypingEngine


@dataclass(slots=True)
class EditorController:
    typing_engine: TypingEngine
    focus_click_enabled: bool = False

    def open_new_file(self, *, stop_requested: Callable[[], bool] | None = None) -> bool:
        return self.typing_engine.send_shortcut(["ControlLeft", "KeyN"], stop_requested=stop_requested)

    def focus_editor(self) -> None:
        if self.focus_click_enabled:
            self.periodic_mouse_activity()

    def move_to_blank_area(self, *, stop_requested: Callable[[], bool] | None = None) -> bool:
        if not self.typing_engine.send_shortcut(["ControlLeft", "End"], stop_requested=stop_requested):
            return False
        return self.typing_engine.send_key_sequence(["Enter", "Enter"], stop_requested=stop_requested)

    def type_template(self, text: str, *, stop_requested: Callable[[], bool] | None = None) -> bool:
        return self.typing_engine.type_text_chunked(text, stop_requested=stop_requested)

    def save_file(self, filename: str | None = None, *, stop_requested: Callable[[], bool] | None = None) -> bool:
        if not self.typing_engine.send_shortcut(["ControlLeft", "KeyS"], stop_requested=stop_requested):
            return False
        if filename:
            if not self.typing_engine.type_text_chunked(filename, stop_requested=stop_requested):
                return False
            return self.typing_engine.send_key_sequence(["Enter"], stop_requested=stop_requested)
        return True

    def key_sequence(self, keys: list[str], *, stop_requested: Callable[[], bool] | None = None) -> bool:
        return self.typing_engine.send_key_sequence(keys, stop_requested=stop_requested)

    def select_with_shift(self, direction: str, count: int, *, stop_requested: Callable[[], bool] | None = None) -> bool:
        if not self.typing_engine.press_key("ShiftLeft", stop_requested=stop_requested):
            return False
        try:
            for _ in range(count):
                if not self.typing_engine.press_key(direction, stop_requested=stop_requested):
                    return False
                if not self.typing_engine.release_key(direction, stop_requested=stop_requested):
                    return False
        finally:
            self.typing_engine.release_key("ShiftLeft", stop_requested=stop_requested)
        return True

    def replace_selection(self, text: str, *, stop_requested: Callable[[], bool] | None = None) -> bool:
        return self.typing_engine.type_text_chunked(text, stop_requested=stop_requested)

    def copy_selection(self, *, stop_requested: Callable[[], bool] | None = None) -> bool:
        return self.typing_engine.send_shortcut(["ControlLeft", "KeyC"], stop_requested=stop_requested)

    def paste_clipboard(self, *, stop_requested: Callable[[], bool] | None = None) -> bool:
        return self.typing_engine.send_shortcut(["ControlLeft", "KeyV"], stop_requested=stop_requested)

    def periodic_mouse_activity(self) -> None:
        self.typing_engine.kvmd_client.send_mouse_relative(1, 0)
        self.typing_engine.kvmd_client.send_mouse_relative(-1, 0)
