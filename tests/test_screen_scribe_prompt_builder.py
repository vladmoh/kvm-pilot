from datetime import datetime, timezone

from screen_scribe.models import SnapshotResult
from screen_scribe.prompt_builder import PromptBuilder


def test_prompt_builder_mentions_visible_only_and_json_contract():
    snapshot = SnapshotResult(
        timestamp=datetime.now(timezone.utc),
        image_bytes=b"123",
        mime_type="image/jpeg",
        sha256="abc123",
        width=1280,
        height=720,
    )

    request = PromptBuilder().build(snapshot, mode="new-file")

    assert "Analyze only what is visible on screen." in request.prompt
    assert "Return strict JSON only." in request.prompt
    assert "detected_language" in request.prompt
    assert request.snapshot_hash == "abc123"
