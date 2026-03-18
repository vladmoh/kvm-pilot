import json
from pathlib import Path

from screen_scribe.ai_planner import AIPlanner
from screen_scribe.config import ScreenScribeSettings
from screen_scribe.models import AnalysisResponse, WorkflowActionType


def test_ai_planner_returns_no_op_for_low_confidence():
    fixture = json.loads(
        Path("tests/fixtures/screen_scribe_low_confidence.json").read_text(encoding="utf-8")
    )
    response = AnalysisResponse(**fixture)
    planner = AIPlanner(ScreenScribeSettings())

    plan = planner.build_plan(response, dry_run=True, allow_save=False)

    assert plan.actions[0].action == WorkflowActionType.NO_OP


def test_ai_planner_enforces_max_chars_and_save_flag():
    response = AnalysisResponse(
        detected_language="python",
        confidence=0.95,
        inferred_file_type=".py",
        coding_style_notes=["snake_case"],
        visible_context_summary="Python module",
        suggested_filename="generated.py",
        generation_rationale="Matches visible style.",
        generated_template="x" * 50,
        insertion_strategy={"mode": "new_file_then_type", "preferred_actions": ["open_new_file", "type_template"]},
        optional_follow_up_actions=[],
        warnings=[],
    )
    settings = ScreenScribeSettings(
        screen_scribe_enable_save=True,
        screen_scribe_max_chars_per_run=10,
    )
    planner = AIPlanner(settings)

    plan = planner.build_plan(response, dry_run=False, allow_save=True)

    assert plan.actions[0].action == WorkflowActionType.OPEN_NEW_FILE
    assert plan.actions[1].parameters["text"] == "x" * 10
    assert plan.actions[-1].action == WorkflowActionType.SAVE_FILE
