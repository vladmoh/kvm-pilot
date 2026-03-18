import json
from pathlib import Path

import pytest

from screen_scribe.models import AnalysisResponse, WorkflowActionType


def test_analysis_response_rejects_invalid_confidence():
    with pytest.raises(Exception):
        AnalysisResponse(
            detected_language="python",
            confidence=1.2,
            inferred_file_type=".py",
            coding_style_notes=[],
            visible_context_summary="x",
            suggested_filename="demo.py",
            generation_rationale="x",
            generated_template="print('x')",
            insertion_strategy={"mode": "append_here", "preferred_actions": ["type_template"]},
            optional_follow_up_actions=[],
            warnings=[],
        )


def test_low_confidence_fixture_allows_empty_template():
    fixture = json.loads(
        Path("tests/fixtures/screen_scribe_low_confidence.json").read_text(encoding="utf-8")
    )
    response = AnalysisResponse(**fixture)

    assert response.confidence == 0.31
    assert response.generated_template == ""
    assert response.insertion_strategy.preferred_actions == [WorkflowActionType.NO_OP]


def test_analysis_response_normalizes_flat_follow_up_actions():
    response = AnalysisResponse(
        detected_language="python",
        confidence=0.9,
        inferred_file_type=".py",
        coding_style_notes=["snake_case"],
        visible_context_summary="summary",
        suggested_filename="demo.py",
        generation_rationale="rationale",
        generated_template="print('x')\n",
        insertion_strategy={"mode": "append_here", "preferred_actions": ["type_template"]},
        optional_follow_up_actions=[{"action": "save_file", "filename": "demo.py"}],
        warnings=[],
    )

    assert response.optional_follow_up_actions[0].action == WorkflowActionType.SAVE_FILE
    assert response.optional_follow_up_actions[0].parameters == {"filename": "demo.py"}


def test_analysis_response_normalizes_action_aliases():
    response = AnalysisResponse(
        detected_language="python",
        confidence=0.9,
        inferred_file_type=".py",
        coding_style_notes=["snake_case"],
        visible_context_summary="summary",
        suggested_filename="demo.py",
        generation_rationale="rationale",
        generated_template="print('x')\n",
        insertion_strategy={
            "mode": "blank-area",
            "preferred_actions": ["type_generated_code", "save"],
        },
        optional_follow_up_actions=[{"action": "copy", "parameters": {}}],
        warnings=[],
    )

    assert response.insertion_strategy.mode.value == "move_to_blank_area_then_type"
    assert response.insertion_strategy.preferred_actions == [
        WorkflowActionType.TYPE_TEMPLATE,
        WorkflowActionType.SAVE_FILE,
    ]
    assert response.optional_follow_up_actions[0].action == WorkflowActionType.COPY_SELECTION


def test_action_alias_substring_coercion():
    assert WorkflowActionType.coerce("replace current selection").value == "replace_selection"
