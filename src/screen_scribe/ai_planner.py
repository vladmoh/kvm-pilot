from __future__ import annotations

from dataclasses import dataclass

from .config import ScreenScribeSettings
from .exceptions import PlannerError
from .models import AnalysisResponse, InsertionMode, WorkflowAction, WorkflowActionType, WorkflowPlan


@dataclass(slots=True)
class AIPlanner:
    settings: ScreenScribeSettings

    def build_plan(self, analysis: AnalysisResponse, dry_run: bool, allow_save: bool) -> WorkflowPlan:
        if analysis.confidence < self.settings.screen_scribe_confidence_threshold and not dry_run:
            raise PlannerError("Analysis confidence below execution threshold")
        if (
            analysis.confidence < self.settings.screen_scribe_confidence_threshold
            and self.settings.screen_scribe_require_high_confidence
        ):
            return WorkflowPlan(
                actions=[WorkflowAction(action=WorkflowActionType.NO_OP, parameters={"reason": "low_confidence"})],
                detected_language=analysis.detected_language,
                confidence=analysis.confidence,
                suggested_filename=analysis.suggested_filename,
                dry_run=dry_run,
                rationale="Confidence below threshold; no execution plan created.",
                warnings=analysis.warnings + ["Low confidence analysis"],
            )

        generated_template = analysis.generated_template[: self.settings.screen_scribe_max_chars_per_run]
        if not generated_template:
            return WorkflowPlan(
                actions=[WorkflowAction(action=WorkflowActionType.NO_OP, parameters={"reason": "empty_template"})],
                detected_language=analysis.detected_language,
                confidence=analysis.confidence,
                suggested_filename=analysis.suggested_filename,
                dry_run=dry_run,
                rationale="No template generated.",
                warnings=analysis.warnings + ["Generated template was empty"],
            )

        actions: list[WorkflowAction] = []
        mode = analysis.insertion_strategy.mode
        if mode == InsertionMode.NEW_FILE_THEN_TYPE:
            actions.append(WorkflowAction(WorkflowActionType.OPEN_NEW_FILE))
        elif mode == InsertionMode.MOVE_TO_BLANK_AREA_THEN_TYPE:
            actions.append(WorkflowAction(WorkflowActionType.MOVE_TO_BLANK_AREA))
        elif mode == InsertionMode.REPLACE_SELECTION:
            actions.append(WorkflowAction(WorkflowActionType.REPLACE_SELECTION, {"text": generated_template}))
        elif mode != InsertionMode.APPEND_HERE:
            raise PlannerError(f"Unsupported insertion mode: {mode}")

        if mode != InsertionMode.REPLACE_SELECTION:
            actions.append(WorkflowAction(WorkflowActionType.TYPE_TEMPLATE, {"text": generated_template}))

        if allow_save and self.settings.screen_scribe_enable_save:
            actions.append(
                WorkflowAction(
                    WorkflowActionType.SAVE_FILE,
                    {"filename": analysis.suggested_filename},
                )
            )

        allowed_follow_up = {
            WorkflowActionType.SAVE_FILE,
            WorkflowActionType.KEY_SEQUENCE,
            WorkflowActionType.SELECT_WITH_SHIFT,
            WorkflowActionType.REPLACE_SELECTION,
            WorkflowActionType.COPY_SELECTION,
            WorkflowActionType.PASTE_CLIPBOARD,
            WorkflowActionType.NO_OP,
        }
        for follow_up in analysis.optional_follow_up_actions:
            if follow_up.action not in allowed_follow_up:
                raise PlannerError(f"Unsupported follow-up action: {follow_up.action}")
            actions.append(follow_up)

        actions = actions[: self.settings.screen_scribe_max_steps]
        return WorkflowPlan(
            actions=actions,
            detected_language=analysis.detected_language,
            confidence=analysis.confidence,
            suggested_filename=analysis.suggested_filename,
            dry_run=dry_run,
            rationale=analysis.generation_rationale,
            warnings=analysis.warnings,
        )
