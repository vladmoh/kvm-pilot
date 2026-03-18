from datetime import datetime, timezone

from screen_scribe.config import ScreenScribeSettings
from screen_scribe.models import (
    AnalysisResponse,
    ExecutionResult,
    SnapshotResult,
    WorkflowAction,
    WorkflowActionType,
    WorkflowPlan,
)
from screen_scribe.workflow_runner import WorkflowRunner


class StubKVMDClient:
    def get_info(self):
        return {"ok": True}

    def get_hid_state(self):
        return {"ok": True}


class StubSnapshotMonitor:
    def capture(self, save_debug=False):
        return SnapshotResult(
            timestamp=datetime.now(timezone.utc),
            image_bytes=b"img",
            mime_type="image/jpeg",
            sha256="hash",
        )


class StubPromptBuilder:
    def build(self, snapshot, mode):
        return type("Request", (), {"prompt": "prompt"})()


class StubAnalyzer:
    def analyze(self, image_bytes, prompt):
        return AnalysisResponse(
            detected_language="python",
            confidence=0.9,
            inferred_file_type=".py",
            coding_style_notes=["snake_case"],
            visible_context_summary="summary",
            suggested_filename="generated.py",
            generation_rationale="rationale",
            generated_template="print('x')\n",
            insertion_strategy={"mode": "append_here", "preferred_actions": ["type_template"]},
            optional_follow_up_actions=[],
            warnings=[],
        )


class StubPlanner:
    def build_plan(self, analysis, dry_run, allow_save):
        return WorkflowPlan(
            actions=[WorkflowAction(WorkflowActionType.TYPE_TEMPLATE, {"text": "print('x')\n"})],
            detected_language="python",
            confidence=analysis.confidence,
            suggested_filename="generated.py",
            dry_run=dry_run,
            rationale="rationale",
        )


class StubEditorController:
    def __init__(self):
        self.typed = []
        self.typing_engine = type("T", (), {"safe_reset": lambda self: None})()

    def type_template(self, text):
        self.typed.append(text)

    def periodic_mouse_activity(self):
        return None


def test_workflow_runner_defaults_to_dry_run():
    runner = WorkflowRunner(
        settings=ScreenScribeSettings(),
        kvmd_client=StubKVMDClient(),
        snapshot_monitor=StubSnapshotMonitor(),
        prompt_builder=StubPromptBuilder(),
        vision_analyzer=StubAnalyzer(),
        ai_planner=StubPlanner(),
        editor_controller=StubEditorController(),
    )

    result = runner.run(execute=False)

    assert isinstance(result, ExecutionResult)
    assert result.success is True
    assert result.dry_run is True


def test_workflow_runner_executes_plan_when_requested():
    editor = StubEditorController()
    runner = WorkflowRunner(
        settings=ScreenScribeSettings(screen_scribe_enable_save=True),
        kvmd_client=StubKVMDClient(),
        snapshot_monitor=StubSnapshotMonitor(),
        prompt_builder=StubPromptBuilder(),
        vision_analyzer=StubAnalyzer(),
        ai_planner=StubPlanner(),
        editor_controller=editor,
    )

    result = runner.run(execute=True, save=True)

    assert result.success is True
    assert editor.typed == ["print('x')\n"]
