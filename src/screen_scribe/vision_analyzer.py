from __future__ import annotations

import base64
import ast
import json
import re
from dataclasses import dataclass, field
from typing import Any

import requests
import yaml

from .config import ScreenScribeSettings
from .exceptions import AnalyzerError
from .exceptions import ScreenScribeConfigError
from .models import AnalysisResponse

ANALYSIS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "detected_language": {"type": "string"},
        "confidence": {"type": "number"},
        "inferred_file_type": {"type": "string"},
        "coding_style_notes": {"type": "array", "items": {"type": "string"}},
        "visible_context_summary": {"type": "string"},
        "suggested_filename": {"type": "string"},
        "generation_rationale": {"type": "string"},
        "generated_template": {"type": "string"},
        "insertion_strategy": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "mode": {"type": "string"},
                "preferred_actions": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["mode", "preferred_actions"],
        },
        "optional_follow_up_actions": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "action": {"type": "string"},
                    "parameters": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {},
                        "required": [],
                    },
                },
                "required": ["action", "parameters"],
            },
        },
        "warnings": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "detected_language",
        "confidence",
        "inferred_file_type",
        "coding_style_notes",
        "visible_context_summary",
        "suggested_filename",
        "generation_rationale",
        "generated_template",
        "insertion_strategy",
        "optional_follow_up_actions",
        "warnings",
    ],
}


@dataclass(slots=True)
class VisionAnalyzer:
    settings: ScreenScribeSettings
    session: requests.Session = field(default_factory=requests.Session)

    def analyze(self, image_bytes: bytes, prompt: str) -> AnalysisResponse:
        if not self.settings.openai_api_key:
            raise AnalyzerError("OPENAI_API_KEY is required for analysis")
        self._ensure_api_available()
        raw_content = self._perform_analysis_request(image_bytes, prompt)
        try:
            return self._parse_response(raw_content)
        except (json.JSONDecodeError, TypeError, ValueError, ScreenScribeConfigError):
            repair_prompt = (
                "Your previous response was invalid. "
                "Return only strict JSON that matches the requested schema.\n\n"
                f"Original prompt:\n{prompt}\n\n"
                f"Previous response:\n{raw_content}"
            )
            repaired_content = self._perform_analysis_request(image_bytes, repair_prompt)
            try:
                return self._parse_response(repaired_content)
            except (json.JSONDecodeError, TypeError, ValueError, ScreenScribeConfigError) as exc:
                excerpt = repaired_content[:400].replace("\n", "\\n")
                raise AnalyzerError(
                    f"Failed to parse analysis response after one repair attempt. Response excerpt: {excerpt}"
                ) from exc

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.settings.openai_api_key}",
            "Content-Type": "application/json",
        }

    def _ensure_api_available(self) -> None:
        models_response = self.session.get(
            "https://api.openai.com/v1/models",
            headers=self._headers(),
            timeout=30,
        )
        if models_response.status_code >= 400:
            detail = self._extract_error_detail(models_response)
            if models_response.status_code == 429:
                raise AnalyzerError(f"OpenAI API unavailable before analysis: {detail}")
            raise AnalyzerError(
                f"OpenAI API preflight failed with status {models_response.status_code}: {detail}"
            )

        completion_response = self.session.post(
            "https://api.openai.com/v1/chat/completions",
            headers=self._headers(),
            json={
                "model": self.settings.openai_model,
                "temperature": 0,
                "max_completion_tokens": 1,
                "messages": [{"role": "user", "content": "ping"}],
            },
            timeout=30,
        )
        if completion_response.status_code < 400:
            return
        detail = self._extract_error_detail(completion_response)
        if completion_response.status_code == 429:
            raise AnalyzerError(f"OpenAI API unavailable before analysis: {detail}")
        raise AnalyzerError(
            f"OpenAI API preflight failed with status {completion_response.status_code}: {detail}"
        )

    def _extract_error_detail(self, response: requests.Response) -> str:
        try:
            payload = response.json()
        except ValueError:
            return response.text or "unknown error"
        error = payload.get("error", {})
        message = error.get("message") or "unknown error"
        code = error.get("code")
        if code:
            return f"{message} (code={code})"
        return message

    def _perform_analysis_request(self, image_bytes: bytes, prompt: str) -> str:
        encoded_image = base64.b64encode(image_bytes).decode("ascii")
        payload = {
            "model": self.settings.openai_model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{encoded_image}"},
                        },
                    ],
                }
            ],
        }
        response = self.session.post(
            "https://api.openai.com/v1/chat/completions",
            headers=self._headers(),
            json=payload,
            timeout=60,
        )
        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            detail = self._extract_error_detail(response)
            raise AnalyzerError(
                f"OpenAI request failed with status {response.status_code}: {detail}"
            ) from exc
        data = response.json()
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AnalyzerError("OpenAI response did not contain message content") from exc
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            text_parts: list[str] = []
            for item in content:
                if not isinstance(item, dict):
                    continue
                text = item.get("text")
                if isinstance(text, str):
                    text_parts.append(text)
            if text_parts:
                return "".join(text_parts)
        raise AnalyzerError("OpenAI response content was not a JSON string payload")

    def _parse_response(self, raw_content: str) -> AnalysisResponse:
        payload = self._extract_json_object(raw_content)
        try:
            parsed = json.loads(payload)
        except json.JSONDecodeError:
            try:
                parsed = yaml.safe_load(payload)
            except yaml.YAMLError:
                try:
                    parsed = ast.literal_eval(payload)
                except (ValueError, SyntaxError):
                    parsed = self._salvage_payload(payload)
        if not isinstance(parsed, dict):
            raise ScreenScribeConfigError("Analysis response must be a JSON object")
        normalized = self._normalize_response_payload(parsed)
        return AnalysisResponse(**normalized)

    def _normalize_response_payload(self, parsed: dict[str, Any]) -> dict[str, Any]:
        result = dict(parsed)
        if isinstance(result.get("coding_style_notes"), str):
            result["coding_style_notes"] = [result["coding_style_notes"]]
        if isinstance(result.get("warnings"), str):
            result["warnings"] = [result["warnings"]]
        result["coding_style_notes"] = list(result.get("coding_style_notes") or [])
        result["warnings"] = list(result.get("warnings") or [])
        result["optional_follow_up_actions"] = list(result.get("optional_follow_up_actions") or [])
        result["generated_template"] = str(result.get("generated_template") or "")
        result["detected_language"] = str(result.get("detected_language") or "unknown")
        result["inferred_file_type"] = str(result.get("inferred_file_type") or "")
        result["visible_context_summary"] = str(result.get("visible_context_summary") or "")
        result["suggested_filename"] = str(result.get("suggested_filename") or "generated.txt")
        result["generation_rationale"] = str(result.get("generation_rationale") or "Generated from visible context.")
        result["confidence"] = float(result.get("confidence", 0.0) or 0.0)
        if not result["generated_template"] and result["confidence"] >= 0.5:
            result["confidence"] = 0.49

        insertion_strategy = result.get("insertion_strategy")
        if isinstance(insertion_strategy, str):
            insertion_strategy = {"mode": insertion_strategy, "preferred_actions": []}
        elif not isinstance(insertion_strategy, dict):
            insertion_strategy = {}
        mode = insertion_strategy.get("mode") or "append_here"
        preferred_actions = insertion_strategy.get("preferred_actions") or []
        if isinstance(preferred_actions, str):
            preferred_actions = [preferred_actions]
        if not preferred_actions:
            mode_to_action = {
                "new_file_then_type": ["open_new_file", "type_template"],
                "move_to_blank_area_then_type": ["move_to_blank_area", "type_template"],
                "replace_selection": ["replace_selection"],
                "append_here": ["type_template"],
            }
            preferred_actions = mode_to_action.get(str(mode), ["type_template"])
        result["insertion_strategy"] = {
            "mode": mode,
            "preferred_actions": preferred_actions,
        }
        normalized_follow_ups: list[dict[str, Any]] = []
        for action in result["optional_follow_up_actions"]:
            if not isinstance(action, dict):
                continue
            action_name = action.get("action")
            if not action_name:
                continue
            if "parameters" in action and isinstance(action["parameters"], dict):
                parameters = dict(action["parameters"])
            else:
                parameters = {key: value for key, value in action.items() if key != "action"}
            normalized_follow_ups.append({"action": action_name, "parameters": parameters})
        result["optional_follow_up_actions"] = normalized_follow_ups
        return result

    def _extract_json_object(self, raw_content: str) -> str:
        stripped = raw_content.strip()
        if stripped.startswith("```"):
            lines = stripped.splitlines()
            if len(lines) >= 3 and lines[0].startswith("```") and lines[-1].startswith("```"):
                stripped = "\n".join(lines[1:-1]).strip()
                if stripped.lower().startswith("json"):
                    stripped = stripped[4:].lstrip()
        if stripped.startswith("{") and stripped.endswith("}"):
            return stripped
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start != -1 and end != -1 and end > start:
            return stripped[start:end + 1]
        return stripped

    def _salvage_payload(self, raw_content: str) -> dict[str, Any]:
        field_order = [
            "detected_language",
            "confidence",
            "inferred_file_type",
            "coding_style_notes",
            "visible_context_summary",
            "suggested_filename",
            "generation_rationale",
            "generated_template",
            "insertion_strategy",
            "optional_follow_up_actions",
            "warnings",
        ]
        blocks: dict[str, str] = {}
        for index, key in enumerate(field_order):
            next_keys = field_order[index + 1 :]
            blocks[key] = self._extract_field_block(raw_content, key, next_keys)
        payload: dict[str, Any] = {
            "detected_language": self._parse_loose_string(blocks["detected_language"], "unknown"),
            "confidence": self._parse_loose_float(blocks["confidence"], 0.0),
            "inferred_file_type": self._parse_loose_string(blocks["inferred_file_type"], ""),
            "coding_style_notes": self._parse_loose_list(blocks["coding_style_notes"]),
            "visible_context_summary": self._parse_loose_string(blocks["visible_context_summary"], ""),
            "suggested_filename": self._parse_loose_string(blocks["suggested_filename"], "generated.txt"),
            "generation_rationale": self._parse_loose_string(blocks["generation_rationale"], ""),
            "generated_template": self._parse_loose_template(blocks["generated_template"]),
            "insertion_strategy": self._parse_loose_object(blocks["insertion_strategy"], {"mode": "append_here", "preferred_actions": ["type_template"]}),
            "optional_follow_up_actions": self._parse_loose_object(blocks["optional_follow_up_actions"], []),
            "warnings": self._parse_loose_list(blocks["warnings"]),
        }
        return payload

    def _extract_field_block(self, raw: str, key: str, next_keys: list[str]) -> str:
        key_pattern = re.compile(rf'"{re.escape(key)}"\s*:\s*', re.DOTALL)
        match = key_pattern.search(raw)
        if not match:
            return ""
        start = match.end()
        end = len(raw)
        for next_key in next_keys:
            next_pattern = re.compile(rf',\s*"{re.escape(next_key)}"\s*:', re.DOTALL)
            next_match = next_pattern.search(raw, start)
            if next_match:
                end = min(end, next_match.start())
        return raw[start:end].strip().rstrip(",")

    def _parse_loose_string(self, value: str, default: str) -> str:
        if not value:
            return default
        text = value.strip()
        if text.startswith('"') and text.endswith('"') and len(text) >= 2:
            text = text[1:-1]
        return bytes(text, "utf-8").decode("unicode_escape")

    def _parse_loose_float(self, value: str, default: float) -> float:
        if not value:
            return default
        text = self._parse_loose_string(value, str(default))
        try:
            return float(text)
        except ValueError:
            return default

    def _parse_loose_list(self, value: str) -> list[str]:
        if not value:
            return []
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            try:
                parsed = yaml.safe_load(value)
            except yaml.YAMLError:
                parsed = None
        if isinstance(parsed, list):
            return [str(item) for item in parsed]
        text = self._parse_loose_string(value, "")
        return [text] if text else []

    def _parse_loose_template(self, value: str) -> str:
        if not value:
            return ""
        text = value.strip()
        if text.startswith('"') and text.endswith('"'):
            text = text[1:-1]
        text = text.replace('\\"', '"').replace("\\n", "\n").replace("\\t", "\t").replace("\\r", "\r")
        return text

    def _parse_loose_object(self, value: str, default: Any) -> Any:
        if not value:
            return default
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            try:
                parsed = yaml.safe_load(value)
                return default if parsed is None else parsed
            except yaml.YAMLError:
                return default
