import pytest

from kvm_pilot.config import (
    DEFAULT_KVMD_BASE_URL,
    DEFAULT_KVMD_TIMEOUT,
    DEFAULT_KVMD_VERIFY_SSL,
    Settings,
)
from kvm_pilot.exceptions import ConfigurationError


def test_from_env_uses_scalar_defaults(monkeypatch):
    for name in (
        "KVMD_BASE_URL",
        "KVMD_USERNAME",
        "KVMD_PASSWORD",
        "KVMD_VERIFY_SSL",
        "KVMD_TIMEOUT",
    ):
        monkeypatch.delenv(name, raising=False)

    settings = Settings.from_env()

    assert settings.kvmd_base_url == DEFAULT_KVMD_BASE_URL
    assert settings.kvmd_username is None
    assert settings.kvmd_password is None
    assert settings.kvmd_verify_ssl is DEFAULT_KVMD_VERIFY_SSL
    assert settings.kvmd_timeout == DEFAULT_KVMD_TIMEOUT


@pytest.mark.parametrize(
    ("raw_value", "expected"),
    [
        ("true", True),
        ("false", False),
        ("1", True),
        ("0", False),
        ("yes", True),
        ("no", False),
        ("on", True),
        ("off", False),
    ],
)
def test_from_env_parses_boolean_values(monkeypatch, raw_value: str, expected: bool):
    monkeypatch.setenv("KVMD_VERIFY_SSL", raw_value)

    settings = Settings.from_env()

    assert settings.kvmd_verify_ssl is expected


def test_from_env_reads_supported_kvmd_env_vars(monkeypatch):
    monkeypatch.setenv("KVMD_BASE_URL", "https://127.0.0.1")
    monkeypatch.setenv("KVMD_USERNAME", "admin")
    monkeypatch.setenv("KVMD_PASSWORD", "secret")
    monkeypatch.setenv("KVMD_VERIFY_SSL", "false")
    monkeypatch.setenv("KVMD_TIMEOUT", "2.5")

    settings = Settings.from_env()

    assert settings.kvmd_base_url == "https://127.0.0.1"
    assert settings.kvmd_username == "admin"
    assert settings.kvmd_password == "secret"
    assert settings.kvmd_verify_ssl is False
    assert settings.kvmd_timeout == 2.5


def test_from_env_rejects_invalid_boolean(monkeypatch):
    monkeypatch.setenv("KVMD_VERIFY_SSL", "maybe")

    with pytest.raises(ConfigurationError):
        Settings.from_env()
