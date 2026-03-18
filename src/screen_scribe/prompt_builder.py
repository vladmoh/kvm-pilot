from __future__ import annotations

from dataclasses import dataclass

from .models import AnalysisRequest, SnapshotResult


@dataclass(slots=True)
class PromptBuilder:
    def build(self, snapshot: SnapshotResult, mode: str | None = None) -> AnalysisRequest:
        prompt = f"""
You are analyzing a single visible editor snapshot for a safe, deterministic coding-assistance workflow.

Rules:
- Analyze only what is visible on screen.
- Do not assume hidden tabs, files, prompts, project state, or hidden context.
- Identify the likely programming language.
- Infer visible coding style and likely logic from the visible area only.
- Generate a new code template in the same language and similar visible style/logic.
- Recommend an insertion strategy from: new_file_then_type, move_to_blank_area_then_type, replace_selection, append_here.
- Return strict JSON only.

Requested JSON fields:
- detected_language
- confidence
- inferred_file_type
- coding_style_notes
- visible_context_summary
- suggested_filename
- generation_rationale
- generated_template
- insertion_strategy
- optional_follow_up_actions
- warnings

Snapshot facts:
- sha256: {snapshot.sha256}
- mime_type: {snapshot.mime_type}
- width: {snapshot.width}
- height: {snapshot.height}
- preferred_mode: {mode or "auto"}
""".strip()
        return AnalysisRequest(prompt=prompt, snapshot_hash=snapshot.sha256, mode=mode)
