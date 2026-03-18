from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field, replace
import json
from pathlib import Path
from typing import Any

import yaml

from .exceptions import MacroValidationError, TemplateRenderError
from .models import MacroAction, MacroDefinition
from .mouse_controller import MouseController
from .template_renderer import TemplateRenderer
from .typing_engine import TypingEngine

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class MacroRunner:
    client: Any
    typing_engine: TypingEngine
    mouse_controller: MouseController
    template_renderer: TemplateRenderer
    repo_root: Path = field(default_factory=lambda: Path(__file__).resolve().parents[2])

    def load_macro(self, macro_path: Path) -> MacroDefinition:
        data = yaml.safe_load(macro_path.read_text(encoding="utf-8")) or {}
        actions = data.get("steps", data.get("actions"))
        if not isinstance(actions, list):
            raise MacroValidationError("Macro file must contain a 'steps' or 'actions' list")
        defaults = data.get("defaults") or {}
        if not isinstance(defaults, dict):
            raise MacroValidationError("Macro 'defaults' must be a mapping when provided")
        parsed_actions: list[MacroAction] = []
        for item in actions:
            if not isinstance(item, dict) or "action" not in item:
                raise MacroValidationError("Each action must be a mapping with an 'action' field")
            action_name = str(item["action"])
            payload = {key: value for key, value in item.items() if key != "action"}
            parsed_actions.append(MacroAction(action=action_name, payload=payload))
        name = data.get("name")
        if name is not None and not isinstance(name, str):
            raise MacroValidationError("Macro 'name' must be a string when provided")
        return MacroDefinition(source=macro_path, name=name, defaults=dict(defaults), actions=parsed_actions)

    def run_macro(self, macro_path: Path) -> None:
        macro = self.load_macro(macro_path)
        for action in macro.actions:
            LOGGER.info("Running action: %s", action.action)
            self._run_action(action, macro)

    def _run_action(self, action: MacroAction, macro: MacroDefinition) -> None:
        match action.action:
            case "type_file":
                self._type_file(action.payload, macro)
            case "type_text":
                self._type_text(action.payload, macro)
            case "type_template":
                self._type_template(action.payload, macro)
            case "wait":
                self._wait(action.payload)
            case "idle_mouse":
                self._idle_mouse(action.payload)
            case "key":
                self._press_key(action.payload)
            case "shortcut":
                self._shortcut(action.payload)
            case "key_sequence":
                self._key_sequence(action.payload)
            case "save_file":
                self.client.send_shortcut(["ControlLeft", "KeyS"])
            case "select_with_shift":
                self._select_with_shift(action.payload)
            case "replace_selection":
                self._replace_selection(action.payload, macro)
            case "backspace":
                self._repeat_key("Backspace", action.payload)
            case "delete":
                self._repeat_key("Delete", action.payload)
            case _:
                raise MacroValidationError(f"Unsupported action: {action.action}")

    def _type_file(self, payload: dict[str, Any], macro: MacroDefinition) -> None:
        raw_path = payload.get("path")
        if not isinstance(raw_path, str):
            raise MacroValidationError("type_file requires 'path'")
        file_path = self._resolve_path(raw_path, macro.source.parent)
        text = file_path.read_bytes().decode("utf-8")
        self._typing_engine_for_action(payload, macro.defaults).type_text(text, self.client.print_text)

    def _type_text(self, payload: dict[str, Any], macro: MacroDefinition) -> None:
        text = payload.get("text")
        if not isinstance(text, str):
            raise MacroValidationError("type_text requires 'text'")
        self._typing_engine_for_action(payload, macro.defaults).type_text(text, self.client.print_text)

    def _type_template(self, payload: dict[str, Any], macro: MacroDefinition) -> None:
        raw_path = payload.get("path")
        if not isinstance(raw_path, str):
            raise MacroValidationError("type_template requires 'path'")
        template_path = self._resolve_path(raw_path, macro.source.parent)
        variables = self._merged_template_vars(payload, macro)
        rendered = self.template_renderer.render(template_path, variables)
        self._typing_engine_for_action(payload, macro.defaults).type_text(rendered, self.client.print_text)

    def _wait(self, payload: dict[str, Any]) -> None:
        seconds = payload.get("seconds")
        milliseconds = payload.get("milliseconds")
        milliseconds = payload.get("ms", milliseconds)
        if seconds is not None:
            time.sleep(float(seconds))
            return
        if milliseconds is not None:
            time.sleep(float(milliseconds) / 1000.0)
            return
        raise MacroValidationError("wait requires 'seconds', 'milliseconds', or 'ms'")

    def _idle_mouse(self, payload: dict[str, Any]) -> None:
        duration = float(payload.get("duration", 0))
        if duration <= 0:
            raise MacroValidationError("idle_mouse requires a positive 'duration'")
        interval = float(payload.get("interval", 30.0))
        distance = int(payload.get("distance", 1))
        self.mouse_controller.idle_mouse(duration=duration, interval=interval, distance=distance)

    def _press_key(self, payload: dict[str, Any]) -> None:
        key = payload.get("key")
        if not isinstance(key, str):
            raise MacroValidationError("key requires 'key'")
        self.client.press_key(key)

    def _shortcut(self, payload: dict[str, Any]) -> None:
        keys = payload.get("keys")
        if isinstance(keys, str):
            parsed_keys = [part.strip() for part in keys.split("+") if part.strip()]
        elif isinstance(keys, list) and all(isinstance(item, str) for item in keys):
            parsed_keys = keys
        else:
            raise MacroValidationError("shortcut requires 'keys' as a string or list of strings")
        if not parsed_keys:
            raise MacroValidationError("shortcut requires at least one key")
        self.client.send_shortcut(parsed_keys)

    def _key_sequence(self, payload: dict[str, Any]) -> None:
        for key in self._parse_keys(payload.get("keys"), "key_sequence"):
            self.client.press_key(key)

    def _select_with_shift(self, payload: dict[str, Any]) -> None:
        keys = self._parse_keys(payload.get("keys"), "select_with_shift")
        self.client.press_key("ShiftLeft", state=True, finish=False)
        for key in keys:
            self.client.press_key(key)
        self.client.press_key("ShiftLeft", state=False)

    def _replace_selection(self, payload: dict[str, Any], macro: MacroDefinition) -> None:
        text = payload.get("text")
        if not isinstance(text, str):
            raise MacroValidationError("replace_selection requires 'text'")
        self._typing_engine_for_action(payload, macro.defaults).type_text(text, self.client.print_text)

    def _repeat_key(self, key_name: str, payload: dict[str, Any]) -> None:
        count = payload.get("count", 1)
        repeat = int(count)
        if repeat < 1:
            raise MacroValidationError(f"{key_name.lower()} requires 'count' >= 1")
        for _ in range(repeat):
            self.client.press_key(key_name)

    def _parse_keys(self, value: Any, action_name: str) -> list[str]:
        if isinstance(value, str):
            keys = [part.strip() for part in value.split("+") if part.strip()]
        elif isinstance(value, list) and all(isinstance(item, str) for item in value):
            keys = value
        else:
            raise MacroValidationError(f"{action_name} requires 'keys' as a string or list of strings")
        if not keys:
            raise MacroValidationError(f"{action_name} requires at least one key")
        return keys

    def _typing_engine_for_action(self, payload: dict[str, Any], defaults: dict[str, Any]) -> TypingEngine:
        chars_per_minute = int(payload.get("chars_per_minute", defaults.get("chars_per_minute", self.typing_engine.chars_per_minute)))
        space_pause_multiplier = float(
            payload.get(
                "space_pause_multiplier",
                defaults.get("space_pause_multiplier", self.typing_engine.space_pause_multiplier),
            )
        )
        punctuation_pause_multiplier = float(
            payload.get(
                "punctuation_pause_multiplier",
                defaults.get(
                    "punctuation_pause_multiplier",
                    self.typing_engine.punctuation_pause_multiplier,
                ),
            )
        )
        if "jitter_pct" in payload:
            random_delay_ratio = float(payload["jitter_pct"]) / 100.0
        elif "jitter_pct" in defaults:
            random_delay_ratio = float(defaults["jitter_pct"]) / 100.0
        else:
            random_delay_ratio = self.typing_engine.random_delay_ratio
        return replace(
            self.typing_engine,
            chars_per_minute=chars_per_minute,
            random_delay_ratio=random_delay_ratio,
            space_pause_multiplier=space_pause_multiplier,
            punctuation_pause_multiplier=punctuation_pause_multiplier,
        )

    def _merged_template_vars(self, payload: dict[str, Any], macro: MacroDefinition) -> dict[str, Any]:
        variables: dict[str, Any] = dict(macro.defaults)
        vars_file = payload.get("vars_file")
        if vars_file is not None:
            if not isinstance(vars_file, str):
                raise MacroValidationError("type_template 'vars_file' must be a string path")
            variables.update(self._load_vars_file(vars_file, macro.source.parent))
        action_vars = payload.get("vars") or {}
        if not isinstance(action_vars, dict):
            raise MacroValidationError("type_template 'vars' must be a mapping")
        variables.update(action_vars)
        return variables

    def _load_vars_file(self, raw_path: str, macro_dir: Path) -> dict[str, Any]:
        vars_path = self._resolve_path(raw_path, macro_dir)
        suffix = vars_path.suffix.lower()
        content = vars_path.read_text(encoding="utf-8")
        try:
            if suffix == ".json":
                data = json.loads(content)
            elif suffix in {".yaml", ".yml"}:
                data = yaml.safe_load(content) or {}
            else:
                raise TemplateRenderError(f"Unsupported vars file extension: {vars_path.suffix}")
        except (json.JSONDecodeError, yaml.YAMLError) as exc:
            raise TemplateRenderError(f"Failed to parse vars file {vars_path}: {exc}") from exc
        if not isinstance(data, dict):
            raise TemplateRenderError(f"Vars file must contain a mapping: {vars_path}")
        return data

    def _resolve_path(self, raw_path: str, macro_dir: Path) -> Path:
        candidates = [(macro_dir / raw_path).resolve(), (self.repo_root / raw_path).resolve()]
        for candidate in candidates:
            if candidate.exists():
                return candidate
        raise TemplateRenderError(f"File not found: {raw_path}")
