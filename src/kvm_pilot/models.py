from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class MacroAction:
    action: str
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class MacroDefinition:
    source: Path
    name: str | None
    defaults: dict[str, Any]
    actions: list[MacroAction]


@dataclass(slots=True)
class HidState:
    keyboard_ready: bool
    mouse_ready: bool
