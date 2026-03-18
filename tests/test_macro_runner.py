from pathlib import Path

import pytest

from kvm_pilot.exceptions import HidUnavailableError, MacroValidationError, TemplateRenderError
from kvm_pilot.macro_runner import MacroRunner
from kvm_pilot.mouse_controller import MouseController
from kvm_pilot.template_renderer import TemplateRenderer
from kvm_pilot.typing_engine import TypingEngine


class FakeClient:
    def __init__(self) -> None:
        self.printed: list[str] = []
        self.keys: list[str] = []
        self.key_events: list[tuple[str, bool | None, bool | None]] = []
        self.shortcuts: list[list[str]] = []
        self.moves: list[tuple[int, int]] = []
        self.mouse_ready = True

    def print_text(self, text: str) -> None:
        self.printed.append(text)

    def press_key(self, key: str, state: bool | None = None, finish: bool | None = None) -> None:
        if state is None and finish is None:
            self.keys.append(key)
        self.key_events.append((key, state, finish))

    def send_shortcut(self, keys: list[str]) -> None:
        self.shortcuts.append(keys)

    def ensure_mouse_ready(self) -> None:
        if not self.mouse_ready:
            raise HidUnavailableError("Mouse HID is not ready")

    def move_mouse(self, delta_x: int, delta_y: int) -> None:
        self.moves.append((delta_x, delta_y))


@pytest.fixture
def runner() -> MacroRunner:
    client = FakeClient()
    engine = TypingEngine(chars_per_minute=300, random_delay_ratio=0.0)
    mouse_controller = MouseController(client=client)
    template_renderer = TemplateRenderer()
    return MacroRunner(
        client=client,
        typing_engine=engine,
        mouse_controller=mouse_controller,
        template_renderer=template_renderer,
    )


def test_run_macro_executes_supported_actions(tmp_path: Path, runner: MacroRunner, monkeypatch):
    input_file = tmp_path / "sample.txt"
    input_file.write_text("from file", encoding="utf-8")
    macro_file = tmp_path / "macro.yaml"
    macro_file.write_text(
        """
actions:
  - action: type_text
    text: hello
  - action: type_file
    path: sample.txt
  - action: shortcut
    keys: ControlLeft+AltLeft+Delete
  - action: key
    key: Enter
  - action: wait
    milliseconds: 5
  - action: idle_mouse
    duration: 1
    interval: 0.5
    distance: 2
""".strip(),
        encoding="utf-8",
    )

    sleeps: list[float] = []
    monkeypatch.setattr("kvm_pilot.typing_engine.time.sleep", sleeps.append)
    monkeypatch.setattr("kvm_pilot.macro_runner.time.sleep", sleeps.append)
    monkeypatch.setattr("kvm_pilot.mouse_controller.time.sleep", sleeps.append)

    runner.run_macro(macro_file)

    assert runner.client.printed == list("hello") + list("from file")
    assert runner.client.shortcuts == [["ControlLeft", "AltLeft", "Delete"]]
    assert runner.client.keys == ["Enter"]
    assert runner.client.moves == [(2, 0), (-2, 0)]
    assert 0.005 in sleeps


def test_load_macro_rejects_invalid_content(tmp_path: Path, runner: MacroRunner):
    macro_file = tmp_path / "macro.yaml"
    macro_file.write_text("actions: {}", encoding="utf-8")

    with pytest.raises(MacroValidationError):
        runner.load_macro(macro_file)


def test_idle_mouse_checks_hid_state(tmp_path: Path, runner: MacroRunner, monkeypatch):
    macro_file = tmp_path / "macro.yaml"
    macro_file.write_text(
        """
actions:
  - action: idle_mouse
    duration: 1
""".strip(),
        encoding="utf-8",
    )
    runner.client.mouse_ready = False
    monkeypatch.setattr("kvm_pilot.mouse_controller.time.sleep", lambda _: None)

    with pytest.raises(HidUnavailableError):
        runner.run_macro(macro_file)


def test_type_template_merges_defaults_vars_file_and_action_vars(
    tmp_path: Path,
    runner: MacroRunner,
    monkeypatch,
):
    template_dir = tmp_path / "templates"
    template_dir.mkdir()
    template_file = template_dir / "demo.py.j2"
    template_file.write_text(
        "class {{ class_name }}:\n    def {{ method_name }}(self):\n        return {{ value }}\n",
        encoding="utf-8",
    )
    vars_file = tmp_path / "vars.yaml"
    vars_file.write_text(
        """
class_name: FromFile
method_name: load_file
value: 2
""".strip(),
        encoding="utf-8",
    )
    macro_file = tmp_path / "macro.yaml"
    macro_file.write_text(
        """
name: template_demo
defaults:
  class_name: FromDefaults
  method_name: load_defaults
  value: 1
  chars_per_minute: 180
steps:
  - action: type_template
    path: templates/demo.py.j2
    vars_file: vars.yaml
    vars:
      method_name: parse_rows
      value: 3
    jitter_pct: 0
""".strip(),
        encoding="utf-8",
    )

    sleeps: list[float] = []
    monkeypatch.setattr("kvm_pilot.typing_engine.time.sleep", sleeps.append)

    runner.run_macro(macro_file)

    rendered = "".join(runner.client.printed)
    assert "class FromFile:" in rendered
    assert "def parse_rows" in rendered
    assert "return 3" in rendered
    assert sleeps


def test_type_template_raises_for_missing_template(tmp_path: Path, runner: MacroRunner):
    macro_file = tmp_path / "macro.yaml"
    macro_file.write_text(
        """
steps:
  - action: type_template
    path: missing.py.j2
""".strip(),
        encoding="utf-8",
    )

    with pytest.raises(TemplateRenderError):
        runner.run_macro(macro_file)


def test_type_template_raises_for_missing_variable(tmp_path: Path, runner: MacroRunner):
    template_dir = tmp_path / "templates"
    template_dir.mkdir()
    (template_dir / "demo.py.j2").write_text("{{ missing_name }}\n", encoding="utf-8")
    macro_file = tmp_path / "macro.yaml"
    macro_file.write_text(
        """
steps:
  - action: type_template
    path: templates/demo.py.j2
""".strip(),
        encoding="utf-8",
    )

    with pytest.raises(TemplateRenderError):
        runner.run_macro(macro_file)


def test_save_file_action_sends_control_s(tmp_path: Path, runner: MacroRunner):
    macro_file = tmp_path / "macro.yaml"
    macro_file.write_text(
        """
steps:
  - action: save_file
""".strip(),
        encoding="utf-8",
    )

    runner.run_macro(macro_file)

    assert runner.client.shortcuts == [["ControlLeft", "KeyS"]]


def test_select_with_shift_holds_shift_across_keys(tmp_path: Path, runner: MacroRunner):
    macro_file = tmp_path / "macro.yaml"
    macro_file.write_text(
        """
steps:
  - action: select_with_shift
    keys: [ArrowRight, ArrowRight, ArrowRight]
""".strip(),
        encoding="utf-8",
    )

    runner.run_macro(macro_file)

    assert runner.client.key_events == [
        ("ShiftLeft", True, False),
        ("ArrowRight", None, None),
        ("ArrowRight", None, None),
        ("ArrowRight", None, None),
        ("ShiftLeft", False, None),
    ]


def test_replace_selection_types_text(tmp_path: Path, runner: MacroRunner, monkeypatch):
    macro_file = tmp_path / "macro.yaml"
    macro_file.write_text(
        """
steps:
  - action: replace_selection
    text: def
    jitter_pct: 0
""".strip(),
        encoding="utf-8",
    )
    monkeypatch.setattr("kvm_pilot.typing_engine.time.sleep", lambda _: None)

    runner.run_macro(macro_file)

    assert runner.client.printed == ["d", "e", "f"]
