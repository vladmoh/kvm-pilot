from __future__ import annotations

import json
import logging
import time
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .exceptions import ExecutionError
from .models import ExecutionLogEntry, ExecutionResult, SnapshotResult, WorkflowActionType

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class WorkflowRunner:
    settings: any
    kvmd_client: any
    snapshot_monitor: any
    prompt_builder: any
    vision_analyzer: any
    ai_planner: any
    editor_controller: any
    logs: list[ExecutionLogEntry] = field(default_factory=list)

    def run(
        self,
        execute: bool = False,
        save: bool = False,
        mode: str | None = None,
        snapshot_path: Path | None = None,
        debug: bool = False,
    ) -> ExecutionResult:
        self.logs = []
        snapshot = None
        analysis = None
        plan = None
        dry_run = not execute
        try:
            self.kvmd_client.get_info()
            self.kvmd_client.get_hid_state()
            snapshot = self._capture_snapshot(snapshot_path, debug)
            request = self.prompt_builder.build(snapshot, mode)
            analysis = self.vision_analyzer.analyze(snapshot.image_bytes, request.prompt)
            plan = self.ai_planner.build_plan(analysis, dry_run=dry_run, allow_save=save)
            if dry_run:
                return ExecutionResult(True, True, snapshot, analysis, plan, self.logs.copy())
            if (
                analysis.confidence < self.settings.screen_scribe_confidence_threshold
                and self.settings.screen_scribe_require_high_confidence
            ):
                return ExecutionResult(
                    False,
                    False,
                    snapshot,
                    analysis,
                    plan,
                    self.logs.copy(),
                    "Confidence below threshold; execution aborted",
                )
            self._execute_plan(plan)
            return ExecutionResult(True, False, snapshot, analysis, plan, self.logs.copy())
        except Exception as exc:
            try:
                self.editor_controller.typing_engine.safe_reset()
            except Exception:
                pass
            return ExecutionResult(
                False,
                dry_run,
                snapshot,
                analysis,
                plan,
                self.logs.copy(),
                str(exc),
            )

    def _capture_snapshot(self, snapshot_path: Path | None, debug: bool):
        started = time.perf_counter()
        if snapshot_path and snapshot_path.exists():
            image_bytes = snapshot_path.read_bytes()
            snapshot = SnapshotResult(
                timestamp=datetime.now(timezone.utc),
                image_bytes=image_bytes,
                mime_type="image/jpeg",
                sha256=hashlib.sha256(image_bytes).hexdigest(),
            )
        else:
            snapshot = self.snapshot_monitor.capture(save_debug=debug)
            if snapshot_path:
                snapshot_path.parent.mkdir(parents=True, exist_ok=True)
                snapshot_path.write_bytes(snapshot.image_bytes)
        self._log(
            "capture_snapshot",
            {"sha256": snapshot.sha256},
            "success",
            int((time.perf_counter() - started) * 1000),
            snapshot_hash=snapshot.sha256,
        )
        return snapshot

    def _execute_plan(self, plan) -> None:
        for index, action in enumerate(plan.actions, start=1):
            started = time.perf_counter()
            params = dict(action.parameters)
            if action.action == WorkflowActionType.OPEN_NEW_FILE:
                self.editor_controller.open_new_file()
            elif action.action == WorkflowActionType.FOCUS_EDITOR:
                self.editor_controller.focus_editor()
            elif action.action == WorkflowActionType.MOVE_TO_BLANK_AREA:
                self.editor_controller.move_to_blank_area()
            elif action.action == WorkflowActionType.TYPE_TEMPLATE:
                self.editor_controller.type_template(params["text"])
            elif action.action == WorkflowActionType.SAVE_FILE:
                if self.settings.screen_scribe_enable_save:
                    self.editor_controller.save_file(params.get("filename"))
            elif action.action == WorkflowActionType.KEY_SEQUENCE:
                self.editor_controller.key_sequence(params["keys"])
            elif action.action == WorkflowActionType.SELECT_WITH_SHIFT:
                self.editor_controller.select_with_shift(params["direction"], int(params["count"]))
            elif action.action == WorkflowActionType.REPLACE_SELECTION:
                self.editor_controller.replace_selection(params["text"])
            elif action.action == WorkflowActionType.COPY_SELECTION:
                self.editor_controller.copy_selection()
            elif action.action == WorkflowActionType.PASTE_CLIPBOARD:
                self.editor_controller.paste_clipboard()
            elif action.action == WorkflowActionType.NO_OP:
                pass
            else:
                raise ExecutionError(f"Unsupported action during execution: {action.action}")
            if index % 3 == 0:
                self.editor_controller.periodic_mouse_activity()
            self._log(
                action.action.value,
                params,
                "success",
                int((time.perf_counter() - started) * 1000),
                confidence=plan.confidence,
            )

    def _log(
        self,
        action_type: str,
        parameters: dict,
        outcome: str,
        duration_ms: int,
        snapshot_hash: str | None = None,
        confidence: float | None = None,
        message: str | None = None,
    ) -> None:
        entry = ExecutionLogEntry(
            timestamp=datetime.now(timezone.utc),
            action_type=action_type,
            parameters=parameters,
            outcome=outcome,
            duration_ms=duration_ms,
            snapshot_hash=snapshot_hash,
            confidence=confidence,
            message=message,
        )
        self.logs.append(entry)
        LOGGER.info(
            json.dumps(
                {
                    "timestamp": entry.timestamp.isoformat(),
                    "action_type": entry.action_type,
                    "parameters": entry.parameters,
                    "outcome": entry.outcome,
                    "duration_ms": entry.duration_ms,
                    "snapshot_hash": entry.snapshot_hash,
                    "confidence": entry.confidence,
                    "message": entry.message,
                }
            )
        )
