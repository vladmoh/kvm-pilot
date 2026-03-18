import json
from pathlib import Path

import pytest

from screen_scribe.config import ScreenScribeSettings
from screen_scribe.exceptions import AnalyzerError
from screen_scribe.vision_analyzer import VisionAnalyzer


class StubAnalyzer(VisionAnalyzer):
    def __init__(self, responses):
        super().__init__(settings=ScreenScribeSettings(openai_api_key="key"))
        self._responses = list(responses)
        self.preflight_calls = 0

    def _ensure_api_available(self) -> None:
        self.preflight_calls += 1

    def _perform_analysis_request(self, image_bytes: bytes, prompt: str) -> str:
        return self._responses.pop(0)


def test_vision_analyzer_repairs_invalid_json_once():
    valid = json.dumps(
        {
            "detected_language": "python",
            "confidence": 0.9,
            "inferred_file_type": ".py",
            "coding_style_notes": ["snake_case"],
            "visible_context_summary": "Python utility module",
            "suggested_filename": "generated.py",
            "generation_rationale": "Matches visible style.",
            "generated_template": "print('hello')\n",
            "insertion_strategy": {"mode": "append_here", "preferred_actions": ["type_template"]},
            "optional_follow_up_actions": [],
            "warnings": []
        }
    )
    analyzer = StubAnalyzer(
        [Path("tests/fixtures/screen_scribe_invalid_output.txt").read_text(encoding="utf-8"), valid]
    )

    result = analyzer.analyze(b"image", "prompt")

    assert analyzer.preflight_calls == 1
    assert result.detected_language == "python"
    assert result.confidence == 0.9


def test_vision_analyzer_parses_fenced_json():
    valid = """```json
{
  "detected_language": "python",
  "confidence": 0.9,
  "inferred_file_type": ".py",
  "coding_style_notes": ["snake_case"],
  "visible_context_summary": "Python utility module",
  "suggested_filename": "generated.py",
  "generation_rationale": "Matches visible style.",
  "generated_template": "print('hello')\\n",
  "insertion_strategy": {"mode": "append_here", "preferred_actions": ["type_template"]},
  "optional_follow_up_actions": [{"action": "save_file", "filename": "generated.py"}],
  "warnings": []
}
```"""
    analyzer = StubAnalyzer([valid])

    result = analyzer.analyze(b"image", "prompt")

    assert result.optional_follow_up_actions[0].parameters == {"filename": "generated.py"}


def test_vision_analyzer_normalizes_loose_payload_shapes():
    raw = """{
      "detected_language": "python",
      "confidence": "0.9",
      "inferred_file_type": "py",
      "coding_style_notes": "snake_case",
      "visible_context_summary": "Python utility module",
      "suggested_filename": "generated.py",
      "generation_rationale": "Matches visible style.",
      "generated_template": "print('hello')\\n",
      "insertion_strategy": "replace_selection",
      "optional_follow_up_actions": [{"action": "save_file", "filename": "generated.py"}],
      "warnings": null
    }"""
    analyzer = StubAnalyzer([raw])

    result = analyzer.analyze(b"image", "prompt")

    assert result.confidence == 0.9
    assert result.insertion_strategy.mode.value == "replace_selection"
    assert result.insertion_strategy.preferred_actions[0].value == "replace_selection"
    assert result.optional_follow_up_actions[0].parameters == {"filename": "generated.py"}


def test_vision_analyzer_downgrades_empty_template_to_low_confidence():
    raw = """{
      "detected_language": "python",
      "confidence": 0.9,
      "inferred_file_type": "py",
      "coding_style_notes": [],
      "visible_context_summary": "summary",
      "suggested_filename": "generated.py",
      "generation_rationale": "rationale",
      "generated_template": "",
      "insertion_strategy": "append_here",
      "optional_follow_up_actions": [],
      "warnings": []
    }"""
    analyzer = StubAnalyzer([raw])

    result = analyzer.analyze(b"image", "prompt")

    assert result.confidence == 0.49


def test_vision_analyzer_salvages_malformed_generated_template_json():
    raw = (
        '{"detected_language":"python","confidence":0.9,"inferred_file_type":"py",'
        '"coding_style_notes":["snake_case"],'
        '"visible_context_summary":"summary",'
        '"suggested_filename":"generated.py",'
        '"generation_rationale":"rationale",'
        '"generated_template":"print("hello")\\nnext_line()",'
        '"insertion_strategy":{"mode":"append_here","preferred_actions":["type_template"]},'
        '"optional_follow_up_actions":[],"warnings":[]}'
    )
    analyzer = StubAnalyzer([raw])

    result = analyzer.analyze(b"image", "prompt")

    assert 'print("hello")' in result.generated_template


def test_vision_analyzer_fails_after_second_invalid_response():
    analyzer = StubAnalyzer(["not json", "still not json"])

    with pytest.raises(AnalyzerError):
        analyzer.analyze(b"image", "prompt")


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text="") -> None:
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text

    def json(self):
        return self._payload


class PreflightSession:
    def __init__(self) -> None:
        self.get_calls = []
        self.post_calls = []

    def get(self, url, headers=None, timeout=None):
        self.get_calls.append((url, headers, timeout))
        return FakeResponse(status_code=200, payload={"data": []})

    def post(self, url, headers=None, json=None, timeout=None):
        self.post_calls.append((url, headers, json, timeout))
        return FakeResponse(
            status_code=429,
            payload={
                "error": {
                    "message": "You exceeded your current quota.",
                    "code": "insufficient_quota",
                }
            },
        )


def test_vision_analyzer_checks_api_before_expensive_request():
    session = PreflightSession()
    analyzer = VisionAnalyzer(
        settings=ScreenScribeSettings(openai_api_key="key"),
        session=session,
    )

    with pytest.raises(AnalyzerError, match="insufficient_quota"):
        analyzer.analyze(b"image", "prompt")

    assert len(session.get_calls) == 1
    assert len(session.post_calls) == 1
    assert session.post_calls[0][2]["messages"] == [{"role": "user", "content": "ping"}]
