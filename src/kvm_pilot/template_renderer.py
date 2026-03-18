from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jinja2 import Environment, StrictUndefined, TemplateError

from .exceptions import TemplateRenderError


@dataclass(slots=True)
class TemplateRenderer:
    def render(self, template_path: Path, variables: dict[str, Any] | None = None) -> str:
        if not template_path.exists():
            raise TemplateRenderError(f"Template file not found: {template_path}")

        suffix = template_path.suffix.lower()
        if suffix not in {".txt", ".j2", ".tmpl"}:
            raise TemplateRenderError(f"Unsupported template extension: {template_path.suffix}")

        content = template_path.read_bytes().decode("utf-8")
        if suffix == ".txt":
            return content

        environment = Environment(
            autoescape=False,
            keep_trailing_newline=True,
            undefined=StrictUndefined,
        )
        try:
            template = environment.from_string(content)
            return template.render(**(variables or {}))
        except TemplateError as exc:
            raise TemplateRenderError(f"Failed to render template {template_path}: {exc}") from exc
