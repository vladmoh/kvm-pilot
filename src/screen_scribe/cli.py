from __future__ import annotations

import argparse
import json
import logging
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
from pathlib import Path

from .ai_planner import AIPlanner
from .config import ScreenScribeSettings
from .control_server import main as control_server_main
from .editor_controller import EditorController
from .kvmd_client import ScreenScribeKVMDClient
from .models import SnapshotResult
from .prompt_builder import PromptBuilder
from .snapshot_monitor import SnapshotMonitor
from .typing_engine import TypingEngine
from .vision_analyzer import VisionAnalyzer
from .workflow_runner import WorkflowRunner


def _build_runner(settings: ScreenScribeSettings) -> WorkflowRunner:
    kvmd_client = ScreenScribeKVMDClient(
        base_url=settings.kvmd_base_url,
        username=settings.kvmd_username,
        password=settings.kvmd_password,
        verify_tls=settings.kvmd_verify_tls,
    )
    snapshot_monitor = SnapshotMonitor(kvmd_client=kvmd_client, debug_dir=settings.screen_scribe_debug_dir)
    prompt_builder = PromptBuilder()
    vision_analyzer = VisionAnalyzer(settings=settings)
    ai_planner = AIPlanner(settings=settings)
    typing_engine = TypingEngine(kvmd_client=kvmd_client, settings=settings)
    editor_controller = EditorController(typing_engine=typing_engine)
    return WorkflowRunner(
        settings=settings,
        kvmd_client=kvmd_client,
        snapshot_monitor=snapshot_monitor,
        prompt_builder=prompt_builder,
        vision_analyzer=vision_analyzer,
        ai_planner=ai_planner,
        editor_controller=editor_controller,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="screen-scribe")
    parser.add_argument("--debug", action="store_true")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("control-server")
    for command in ("smoke-test", "capture", "analyze", "plan", "run"):
        command_parser = subparsers.add_parser(command)
        command_parser.add_argument("--dry-run", action="store_true")
        command_parser.add_argument("--execute", action="store_true")
        command_parser.add_argument("--mode", choices=["new-file", "blank-area", "replace-selection", "append"])
        command_parser.add_argument("--save", action="store_true")
        command_parser.add_argument("--output-json", action="store_true")
        command_parser.add_argument("--snapshot-path", type=Path)
        command_parser.add_argument("--max-chars", type=int)
        command_parser.add_argument("--confidence-threshold", type=float)
    return parser.parse_args()


def _serialize_result(result) -> dict:
    return {
        "success": result.success,
        "dry_run": result.dry_run,
        "error": result.error,
        "snapshot": None if result.snapshot is None else {**asdict(result.snapshot), "image_bytes": None},
        "analysis": None if result.analysis is None else asdict(result.analysis),
        "plan": None if result.plan is None else asdict(result.plan),
        "logs": [asdict(entry) for entry in result.logs],
    }


def _load_or_capture_snapshot(runner: WorkflowRunner, snapshot_path: Path | None, debug: bool) -> SnapshotResult:
    if snapshot_path and snapshot_path.exists():
        image_bytes = snapshot_path.read_bytes()
        return SnapshotResult(
            timestamp=datetime.now(timezone.utc),
            image_bytes=image_bytes,
            mime_type="image/jpeg",
            sha256=hashlib.sha256(image_bytes).hexdigest(),
        )
    snapshot = runner.snapshot_monitor.capture(save_debug=debug)
    if snapshot_path:
        snapshot_path.parent.mkdir(parents=True, exist_ok=True)
        snapshot_path.write_bytes(snapshot.image_bytes)
    return snapshot


def main() -> int:
    args = parse_args()
    logging.basicConfig(level=logging.DEBUG if args.debug else logging.INFO)
    if args.command == "control-server":
        return control_server_main()
    settings = ScreenScribeSettings.from_env()
    if args.max_chars is not None:
        settings.screen_scribe_max_chars_per_run = args.max_chars
    if args.confidence_threshold is not None:
        settings.screen_scribe_confidence_threshold = args.confidence_threshold
    runner = _build_runner(settings)

    if args.command == "smoke-test":
        payload = {
            "info": runner.kvmd_client.get_info(),
            "hid": runner.kvmd_client.get_hid_state(),
            "streamer": runner.kvmd_client.get_streamer_state(),
            "keymaps": runner.kvmd_client.get_keymaps(),
        }
        print(json.dumps(payload, indent=2))
        return 0

    if args.command == "capture":
        snapshot = _load_or_capture_snapshot(runner, args.snapshot_path, args.debug)
        payload = {**asdict(snapshot), "image_bytes": None}
        print(json.dumps(payload, indent=2, default=str))
        return 0

    if args.command == "analyze":
        snapshot = _load_or_capture_snapshot(runner, args.snapshot_path, args.debug)
        request = runner.prompt_builder.build(snapshot, args.mode)
        analysis = runner.vision_analyzer.analyze(snapshot.image_bytes, request.prompt)
        print(json.dumps(asdict(analysis), indent=2, default=str))
        return 0

    if args.command == "plan":
        snapshot = _load_or_capture_snapshot(runner, args.snapshot_path, args.debug)
        request = runner.prompt_builder.build(snapshot, args.mode)
        analysis = runner.vision_analyzer.analyze(snapshot.image_bytes, request.prompt)
        plan = runner.ai_planner.build_plan(analysis, dry_run=True, allow_save=args.save)
        print(json.dumps(asdict(plan), indent=2, default=str))
        return 0

    result = runner.run(
        execute=args.execute,
        save=args.save,
        mode=args.mode,
        snapshot_path=args.snapshot_path,
        debug=args.debug,
    )
    if args.output_json:
        print(json.dumps(_serialize_result(result), indent=2, default=str))
    else:
        print(f"success={result.success} dry_run={result.dry_run} error={result.error}")
    return 0 if result.success else 1


if __name__ == "__main__":
    raise SystemExit(main())
