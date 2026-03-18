from pathlib import Path

import pytest

from kvm_pilot.exceptions import TemplateRenderError
from kvm_pilot.template_renderer import TemplateRenderer


def test_plain_text_template_is_returned_as_is(tmp_path: Path):
    template = tmp_path / "snippet.txt"
    template.write_bytes("line one\r\nline two\r\n".encode("utf-8"))

    rendered = TemplateRenderer().render(template)

    assert rendered == "line one\r\nline two\r\n"


def test_jinja_template_is_rendered(tmp_path: Path):
    template = tmp_path / "demo.py.j2"
    template.write_text("class {{ class_name }}:\n    pass\n", encoding="utf-8")

    rendered = TemplateRenderer().render(template, {"class_name": "FileProcessor"})

    assert rendered == "class FileProcessor:\n    pass\n"


def test_missing_variable_raises_clear_error(tmp_path: Path):
    template = tmp_path / "demo.py.j2"
    template.write_text("{{ class_name }}\n", encoding="utf-8")

    with pytest.raises(TemplateRenderError):
        TemplateRenderer().render(template, {})


def test_missing_template_file_raises_clear_error(tmp_path: Path):
    with pytest.raises(TemplateRenderError):
        TemplateRenderer().render(tmp_path / "missing.j2")
