from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

from .exceptions import PlannerError, ScreenScribeConfigError


class WorkflowActionType(str, Enum):
    OPEN_NEW_FILE = "open_new_file"
    FOCUS_EDITOR = "focus_editor"
    MOVE_TO_BLANK_AREA = "move_to_blank_area"
    TYPE_TEMPLATE = "type_template"
    SAVE_FILE = "save_file"
    KEY_SEQUENCE = "key_sequence"
    SELECT_WITH_SHIFT = "select_with_shift"
    REPLACE_SELECTION = "replace_selection"
    COPY_SELECTION = "copy_selection"
    PASTE_CLIPBOARD = "paste_clipboard"
    NO_OP = "no_op"

    @classmethod
    def coerce(cls, value: str | "WorkflowActionType") -> "WorkflowActionType":
        if isinstance(value, cls):
            return value
        normalized = str(value).strip().lower().replace("-", "_").replace(" ", "_")
        aliases = {
            "type_generated_code": cls.TYPE_TEMPLATE,
            "type_code": cls.TYPE_TEMPLATE,
            "type": cls.TYPE_TEMPLATE,
            "save": cls.SAVE_FILE,
            "save_as": cls.SAVE_FILE,
            "focus": cls.FOCUS_EDITOR,
            "open_file": cls.OPEN_NEW_FILE,
            "new_file": cls.OPEN_NEW_FILE,
            "move_blank_area": cls.MOVE_TO_BLANK_AREA,
            "replace": cls.REPLACE_SELECTION,
            "copy": cls.COPY_SELECTION,
            "paste": cls.PASTE_CLIPBOARD,
            "noop": cls.NO_OP,
        }
        if normalized in aliases:
            return aliases[normalized]
        contains_aliases = {
            "type": cls.TYPE_TEMPLATE,
            "save": cls.SAVE_FILE,
            "focus": cls.FOCUS_EDITOR,
            "new_file": cls.OPEN_NEW_FILE,
            "blank_area": cls.MOVE_TO_BLANK_AREA,
            "replace": cls.REPLACE_SELECTION,
            "copy": cls.COPY_SELECTION,
            "paste": cls.PASTE_CLIPBOARD,
            "noop": cls.NO_OP,
        }
        for needle, target in contains_aliases.items():
            if needle in normalized:
                return target
        return cls(normalized)


class InsertionMode(str, Enum):
    NEW_FILE_THEN_TYPE = "new_file_then_type"
    MOVE_TO_BLANK_AREA_THEN_TYPE = "move_to_blank_area_then_type"
    REPLACE_SELECTION = "replace_selection"
    APPEND_HERE = "append_here"

    @classmethod
    def coerce(cls, value: str | "InsertionMode") -> "InsertionMode":
        if isinstance(value, cls):
            return value
        normalized = str(value).strip().lower().replace("-", "_").replace(" ", "_")
        aliases = {
            "new_file": cls.NEW_FILE_THEN_TYPE,
            "new_file_then_write": cls.NEW_FILE_THEN_TYPE,
            "blank_area": cls.MOVE_TO_BLANK_AREA_THEN_TYPE,
            "move_to_blank_area": cls.MOVE_TO_BLANK_AREA_THEN_TYPE,
            "append": cls.APPEND_HERE,
            "replace": cls.REPLACE_SELECTION,
        }
        if normalized in aliases:
            return aliases[normalized]
        contains_aliases = {
            "new_file": cls.NEW_FILE_THEN_TYPE,
            "blank_area": cls.MOVE_TO_BLANK_AREA_THEN_TYPE,
            "replace": cls.REPLACE_SELECTION,
            "append": cls.APPEND_HERE,
        }
        for needle, target in contains_aliases.items():
            if needle in normalized:
                return target
        return cls(normalized)


@dataclass(slots=True)
class SnapshotResult:
    timestamp: datetime
    image_bytes: bytes
    mime_type: str
    sha256: str
    width: int | None = None
    height: int | None = None
    saved_path: str | None = None


@dataclass(slots=True)
class AnalysisRequest:
    prompt: str
    snapshot_hash: str
    mode: str | None = None


@dataclass(slots=True)
class InsertionStrategy:
    mode: InsertionMode
    preferred_actions: list[WorkflowActionType]

    def __post_init__(self) -> None:
        self.mode = InsertionMode.coerce(self.mode)
        self.preferred_actions = [WorkflowActionType.coerce(action) for action in self.preferred_actions]


@dataclass(slots=True)
class WorkflowAction:
    action: WorkflowActionType
    parameters: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.action = WorkflowActionType.coerce(self.action)
        if self.parameters is None:
            self.parameters = {}


@dataclass(slots=True)
class AnalysisResponse:
    detected_language: str
    confidence: float
    inferred_file_type: str
    coding_style_notes: list[str]
    visible_context_summary: str
    suggested_filename: str
    generation_rationale: str
    generated_template: str
    insertion_strategy: InsertionStrategy
    optional_follow_up_actions: list[WorkflowAction] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not 0.0 <= self.confidence <= 1.0:
            raise ScreenScribeConfigError("Analysis confidence must be between 0 and 1")
        if not self.generated_template and self.confidence >= 0.5:
            raise ScreenScribeConfigError(
                "generated_template may only be empty for low-confidence analysis results"
            )
        if not isinstance(self.insertion_strategy, InsertionStrategy):
            self.insertion_strategy = InsertionStrategy(**self.insertion_strategy)
        normalized_actions: list[WorkflowAction] = []
        for action in self.optional_follow_up_actions:
            if isinstance(action, WorkflowAction):
                normalized_actions.append(action)
                continue
            if not isinstance(action, dict) or "action" not in action:
                raise ScreenScribeConfigError("optional_follow_up_actions entries must contain an action")
            if "parameters" in action and isinstance(action["parameters"], dict):
                parameters = dict(action["parameters"])
            else:
                parameters = {key: value for key, value in action.items() if key != "action"}
            normalized_actions.append(
                WorkflowAction(action=action["action"], parameters=parameters)
            )
        self.optional_follow_up_actions = normalized_actions


@dataclass(slots=True)
class WorkflowPlan:
    actions: list[WorkflowAction]
    detected_language: str
    confidence: float
    suggested_filename: str
    dry_run: bool
    rationale: str
    warnings: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.actions = [
            action if isinstance(action, WorkflowAction) else WorkflowAction(**action)
            for action in self.actions
        ]
        if not self.actions:
            raise PlannerError("Workflow plan must contain at least one action")


@dataclass(slots=True)
class ExecutionLogEntry:
    timestamp: datetime
    action_type: str
    parameters: dict[str, Any]
    outcome: str
    duration_ms: int
    snapshot_hash: str | None = None
    confidence: float | None = None
    message: str | None = None


@dataclass(slots=True)
class ExecutionResult:
    success: bool
    dry_run: bool
    snapshot: SnapshotResult | None
    analysis: AnalysisResponse | None
    plan: WorkflowPlan | None
    logs: list[ExecutionLogEntry]
    error: str | None = None
